# preprocess_service/app/utils/epic_detection_helpers.py
from sqlalchemy.orm import Session
from app.models import Epic, DocumentChunk, ChunkStatus, ArtifactChunk, TaskType, EpicEnrichmentStatus, PromptTemplate, EpicConsolidationTemp
from app.utils.chunker import get_chunks_from_text
from app.utils.estimators import estimate_tokens
from app.core.config import settings
from datetime import datetime, timezone
from typing import List, Dict, Tuple, Optional, Any
import uuid
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

def get_ordered_existing_epics_for_context(request_id: str, db: Session) -> List[Tuple[int, str, Optional[str], Optional[List[str]]]]:
    """
    Retorna lista de tuplas (id, title, description) de épicos existentes para a sessão,
    ordenados pelos mais recentemente criados/atualizados primeiro.
    A descrição é a completa, o truncamento será feito ao construir a string de contexto.
    """
    return (
        db.query(Epic.id, Epic.title, Epic.description, Epic.tags)
          .filter(Epic.session_id == request_id)
          .order_by(Epic.created_at.desc(), Epic.id.desc())
          .all()
    )

def build_dynamic_epic_context_string(
    existing_epics: List[Tuple[int, str, Optional[str], Optional[List[str]]]],
    available_tokens_for_context: int,
    tokenizer_name: str,
    max_desc_chars_per_epic: int = 150
) -> Tuple[str, List[int]]:
    """
    Constrói a string de contexto dos épicos existentes, respeitando o limite de tokens.
    Prioriza os épicos mais recentes (conforme a ordem da lista 'existing_epics').
    Retorna a string de contexto e a lista de IDs dos épicos que foram incluídos.
    """
    if not existing_epics or available_tokens_for_context <= 0:
        return "Nenhum épico previamente detectado nesta sessão ou sem espaço para contexto.", []

    selected_epic_parts_for_prompt = []
    included_epic_ids = []
    tokens_used_by_context = 0
    initial_message_if_truncated = "Contexto de épicos existentes parcialmente incluído devido ao limite de tokens:\n"
    # tokens_initial_message = estimate_tokens(initial_message_if_truncated, tokenizer_name) if len(existing_epics) > 0 else 0
    
    for epic_id, title, description, tags in existing_epics:
        desc_brief = (description or "")[:max_desc_chars_per_epic]
        if description and len(description) > max_desc_chars_per_epic:
            desc_brief += "..."
        elif not description:
            desc_brief = "N/A"
        
        tags_str = (", ".join(tags)) if tags else "Nenhuma"
        context_line = f"- Epic ID {epic_id}: {title} (Tags: {tags_str}) - Desc. Breve: {desc_brief}"

        tokens_this_line = estimate_tokens(context_line + "\n", tokenizer_name)

        if (tokens_used_by_context + tokens_this_line) <= available_tokens_for_context:
            selected_epic_parts_for_prompt.append(context_line)
            included_epic_ids.append(epic_id)
            tokens_used_by_context += tokens_this_line
        else:
            logger.warning(f"[CONTEXT_BUILDER] Contexto de épicos truncado. Disponível: {available_tokens_for_context}, Usado até agora: {tokens_used_by_context}, Próxima linha ({epic_id}) precisaria de: {tokens_this_line} tokens.")
            break 
            
    if not selected_epic_parts_for_prompt:
        return "Contexto de épicos existentes muito longo para ser incluído (nenhum épico coube).", []

    final_context_str = "\n".join(reversed(selected_epic_parts_for_prompt))
    if len(selected_epic_parts_for_prompt) < len(existing_epics):
        tokens_initial_message = estimate_tokens(initial_message_if_truncated, tokenizer_name)
        if (tokens_used_by_context + tokens_initial_message) <= available_tokens_for_context:
             final_context_str = initial_message_if_truncated + final_context_str
        else:
             logger.warning("[CONTEXT_BUILDER] Mensagem de truncamento não coube com os épicos selecionados, omitindo mensagem de truncamento.")
    
    return final_context_str, list(reversed(included_epic_ids))


def upsert_document_chunks(
    db: Session,
    request_id: str,
    raw_text_input: str,
    project_id_int: int,
    project_id_obj: Optional[uuid.UUID]
) -> List[DocumentChunk]:
    """
    Gera chunks, persiste/atualiza DocumentChunk no DB e retorna a lista ordenada.
    Esta função agora realiza o commit das alterações dos chunks.
    """
    logger.info(f"[CHUNK_HELPER] Gerando e persistindo chunks para request_id: {request_id}")
    chunks_data_from_generator = get_chunks_from_text(raw_text_input)
    logger.info(f"[CHUNK_HELPER] {len(chunks_data_from_generator)} chunks brutos gerados.")

    if not chunks_data_from_generator:
        return []

    existing_chunks_map: Dict[int, DocumentChunk] = {
        c.chunk_index: c for c in db.query(DocumentChunk)
            .filter(DocumentChunk.session_id == request_id)
            .all()
    }
    logger.debug(f"[CHUNK_HELPER] {len(existing_chunks_map)} chunks existentes encontrados para request_id: {request_id}")

    for idx, chunk_info in enumerate(chunks_data_from_generator):
        existing_chunk = existing_chunks_map.get(idx)
        if existing_chunk:
            existing_chunk.chunk_text_original = chunk_info["text"]
            existing_chunk.chunk_metadata = chunk_info.get("metadata")
            existing_chunk.status = ChunkStatus.PENDING
            existing_chunk.error_message = None
            existing_chunk.updated_at = datetime.now(timezone.utc)
        else:
            new_chunk = DocumentChunk(
                session_id=request_id,
                team_project_id=project_id_int,
                project_id=project_id_obj,
                chunk_index=idx,
                chunk_text_original=chunk_info["text"],
                chunk_metadata=chunk_info.get("metadata"),
                status=ChunkStatus.PENDING
            )
            db.add(new_chunk)
    
    try:
        db.commit()
        logger.info(f"[CHUNK_HELPER] Chunks persistidos/atualizados para request_id: {request_id}")
    except Exception as e:
        db.rollback()
        logger.error(f"[CHUNK_HELPER] Erro ao commitar chunks para request_id: {request_id} - {e}", exc_info=True)
        raise

    persisted_chunks_ordered = (
        db.query(DocumentChunk)
          .filter(DocumentChunk.session_id == request_id)
          .order_by(DocumentChunk.chunk_index)
          .all()
    )
    return persisted_chunks_ordered


def process_llm_detection_response(
    db: Session,
    parsed_llm_data: Any,
    chunk: DocumentChunk,
    request_id: str
) -> List[EpicConsolidationTemp]:
    """
    Processa a resposta do LLM para um chunk, criando ou atualizando épicos na tabela temporária
    e garantindo que todas as associações de chunk sejam salvas corretamente na coluna JSONB.
    Retorna a lista de épicos temporários que foram criados (não atualizados).
    """
    newly_created_temp_epics = []

    # 1. Processar novos épicos detectados (`new_epics`)
    for epic_detail in parsed_llm_data.new_epics:
        # Tenta encontrar um épico temporário existente com o mesmo título na sessão
        temp_epic = db.query(EpicConsolidationTemp).filter(
            EpicConsolidationTemp.session_id == request_id,
            EpicConsolidationTemp.temp_epic_title == epic_detail.title
        ).with_for_update().first()

        if temp_epic:
            # Se existe, atualiza a lista de chunks associados (se o chunk atual não estiver lá)
            if chunk.id not in temp_epic.associated_chunk_ids:
                # O SQLAlchemy não detecta a mudança em "append", então reatribuímos a lista.
                new_chunk_ids = temp_epic.associated_chunk_ids + [chunk.id]
                temp_epic.associated_chunk_ids = new_chunk_ids
                logger.info(f"[TEMP_EPIC_UPSERT] Chunk ID {chunk.id} adicionado ao épico temporário existente '{temp_epic.temp_epic_title[:30]}'.")
        else:
            # Se não existe, cria um novo registro
            temp_epic = EpicConsolidationTemp(
                session_id=request_id,
                temp_epic_title=epic_detail.title,
                temp_epic_description=epic_detail.description,
                temp_epic_tags=epic_detail.tags,
                associated_chunk_ids=[chunk.id]  # Inicia a lista com o chunk atual
            )
            db.add(temp_epic)
            newly_created_temp_epics.append(temp_epic)
            logger.info(f"[TEMP_EPIC_UPSERT] Novo épico temporário '{temp_epic.temp_epic_title[:30]}' criado com chunk ID {chunk.id}.")

    # 2. Processar associações com épicos existentes (`relevant_existing_epic_ids`)
    # O contexto pode conter IDs de épicos finais (positivos) ou temporários.
    # A lógica aqui só se importa com os IDs de épicos TEMPORÁRIOS.
    for existing_epic_id in parsed_llm_data.relevant_existing_epic_ids:
        # Tenta encontrar o épico na tabela temporária
        temp_epic = db.query(EpicConsolidationTemp).filter(
            EpicConsolidationTemp.id == existing_epic_id,
            EpicConsolidationTemp.session_id == request_id
        ).with_for_update().first()

        if temp_epic:
            if chunk.id not in temp_epic.associated_chunk_ids:
                new_chunk_ids = temp_epic.associated_chunk_ids + [chunk.id]
                temp_epic.associated_chunk_ids = new_chunk_ids
                logger.info(f"[TEMP_EPIC_ASSOCIATION] Chunk ID {chunk.id} associado ao épico temporário existente ID {existing_epic_id}.")
        else:
            # Se o ID não for de um épico temporário, logamos um aviso.
            # A associação com épicos FINAIS será feita após a consolidação.
            logger.warning(f"[TEMP_EPIC_ASSOCIATION] LLM sugeriu associação com ID {existing_epic_id}, que não corresponde a um épico temporário válido nesta sessão. Esta associação será ignorada nesta fase.")
            
    # O flush é necessário para obter os IDs dos novos épicos antes de retornar
    if newly_created_temp_epics:
        try:
            db.flush()
            for temp_epic in newly_created_temp_epics:
                db.refresh(temp_epic) # Garante que o ID está carregado
        except Exception as e:
            logger.error(f"[TEMP_EPIC_UPSERT] Falha no db.flush() para obter IDs de novos épicos temporários. Erro: {e}", exc_info=True)
            return [] # Retorna vazio para sinalizar a falha

    return newly_created_temp_epics
