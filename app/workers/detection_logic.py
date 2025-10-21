# preprocess_service/app/workers/detection_logic.py
from uuid import UUID
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError
from app.database import SessionLocal
from app.models import Request, DocumentChunk, Epic, ChunkStatus, Status, EpicEnrichmentStatus, ArtifactChunk, TaskType
from app.agents.llm_agent import LLMAgent
from app.utils.rabbitmq import RabbitMQProducer
from app.core.config import settings
from app.utils.logger import setup_logger
from app.utils.prompts import get_prompt_data_for_task
from app.utils.estimators import estimate_tokens
from app.utils.anonymizer import anonymize_text
from app.utils.parsers import parse_epic_detection_response
from app.utils.epic_detection_helpers import (
    get_ordered_existing_epics_for_context,
    build_dynamic_epic_context_string,
    upsert_document_chunks,
    process_llm_detection_response
)
import uuid
from datetime import datetime, timezone
import traceback
from typing import List, Optional, Tuple, Dict, Any
from app.utils.event_logger import log_processing_event
import json
from app.models import EpicConsolidationTemp

logger = setup_logger(__name__)

def _update_request_status_detection(db: Session, request_id: str, status: Status, error_message: str | None = None):
    try:
        req = db.query(Request).filter(Request.request_id == request_id).with_for_update().first()
        if req:
            req.status = status.value
            req.error_message = error_message
            req.updated_at = datetime.now(timezone.utc)
            logger.info(f"[DETECTION_LOGIC] Set Request {request_id} status to {status.value}")
        else:
            logger.warning(f"[DETECTION_LOGIC] Request {request_id} not found for status update.")
    except Exception as e:
        logger.error(f"[DETECTION_LOGIC] Failed to set Request status for {request_id}: {e}", exc_info=True)

def _update_chunk_status_detection(db: Session, chunk_id: int, status: ChunkStatus, error_message: str | None = None):
     try:
        chunk = db.query(DocumentChunk).filter(DocumentChunk.id == chunk_id).with_for_update().first()
        if chunk:
            chunk.status = status
            chunk.error_message = error_message
            chunk.updated_at = datetime.now(timezone.utc)
            logger.debug(f"[DETECTION_LOGIC] Set DocumentChunk {chunk_id} status to {status.value}")
        else:
            logger.warning(f"[DETECTION_LOGIC] DocumentChunk {chunk_id} not found for status update.")
     except Exception as e:
        logger.error(f"[DETECTION_LOGIC] Failed to set DocumentChunk status for {chunk_id}: {e}", exc_info=True)
        raise

def _send_catastrophic_failure_notification_detection(request_id: str, error_message: str | None):
    producer = None
    try:
        producer = RabbitMQProducer()
        message = {
            "request_id": request_id,
            "status": Status.FAILED.value,
            "epic_ids": [],
            "error_message": f"DETECTION PHASE FAILED: {error_message}",
        }
        producer.publish(message=message, queue_name=settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE)
        logger.info(f"[DETECTION_LOGIC] Sent catastrophic failure notification for request_id {request_id}")
    except Exception as e:
        logger.error(f"[DETECTION_LOGIC] Failed to send catastrophic failure notification for {request_id}: {e}", exc_info=True)
    finally:
        if producer: producer.close()

# --- Lógica Principal da Sub-Fase 1: Detecção de Épicos ---
def process_document_for_epic_detection(
    request_id: str,
    project_id_int: int,
    project_id_str: str | None,
    text: str,
    language: str,
    use_anonymization: bool,
    enqueue_enrichment_task: bool = True
) -> List[int]:
    logger.info(
        f"[DETECTION_LOGIC] Starting for request_id: {request_id}, project_id_int: {project_id_int}, lang: {language}, "
        f"use_anonymization_flag: {use_anonymization}"
    )
    llm_agent = LLMAgent()
    all_detected_or_associated_epic_ids_for_session: List[int] = []
    total_detection_prompt_tokens = 0
    total_detection_completion_tokens = 0
    newly_created_epics_in_session: List[Epic] = []
    final_epic_ids: List[int] = []
    failed_chunks_count = 0
    project_id_obj = uuid.UUID(project_id_str) if project_id_str else None

    model_total_context_window = settings.MAX_TOKENS_INPUT_DETECTION 
    max_tokens_for_llm_output = settings.MAX_TOKENS_OUTPUT_DETECTION
    buffer_tokens_detection = 150

    effective_prompt_token_limit = model_total_context_window - max_tokens_for_llm_output - buffer_tokens_detection
    logger.info(f"[DETECTION_LOGIC] Configured limits: ModelTotal={model_total_context_window}, MaxOutput={max_tokens_for_llm_output}, Buffer={buffer_tokens_detection} => EffectiveInputLimit={effective_prompt_token_limit}")


    with SessionLocal() as db:
        try:
            # 1. Get/Create/Update Request PRIMEIRO
            req = db.query(Request).filter_by(request_id=request_id).first()
            if not req:
                req = Request(
                    request_id=request_id, 
                    team_project_id=project_id_int, 
                    project_id=project_id_obj, 
                    status=Status.PENDING,
                    parent=0,  # Valor padrão para coluna obrigatória
                    parent_type='preprocessing',  # Valor padrão
                    task_type='preprocessing'  # Valor padrão
                )
                db.add(req)
                db.commit()  # Commit para criar o Request antes de criar ProcessingEvent
            else:
                req.status = Status.PENDING; req.error_message = None
                req.updated_at = datetime.now(timezone.utc)
                db.commit()
            
            # Log do início da fase de detecção APÓS criar o Request
            log_processing_event(db, request_id, "detection_phase_started", {"language": language, "use_anonymization": use_anonymization})
            logger.info(f"[DETECTION_LOGIC] Request {request_id} status set to PROCESSING.")

            # 2. Obter/Criar Chunks
            persisted_chunks = upsert_document_chunks(db, request_id, text, project_id_int, project_id_obj)
            if not persisted_chunks:
                logger.warning(f"[DETECTION_LOGIC] No chunks for request_id: {request_id}.")
                _update_request_status_detection(db, request_id, Status.PROCESSING, "Detection complete; no chunks for enrichment.")
                db.commit()
                from app.workers.tasks import enrich_detected_epics_task
                enrich_detected_epics_task.delay(request_id=request_id, detected_epic_ids=[], language=language)
                return []

            # 3. Loop Sequencial para Detecção de Épicos
            logger.info(f"[DETECTION_LOGIC] Starting Epic detection loop for {len(persisted_chunks)} chunks, request_id: {request_id}")
            # O contexto agora será uma mistura de épicos finais (da tabela Epic) e temporários (da tabela EpicConsolidationTemp)
            # Vamos construir essa lista de forma inteligente antes de cada chamada.

            for chunk in persisted_chunks:
                # --- CONSTRUÇÃO DE CONTEXTO DINÂMICO ---
                # 1. Pega épicos finais já persistidos
                final_epics_context = get_ordered_existing_epics_for_context(request_id, db)

                # 2. Pega épicos temporários já criados nesta sessão
                temp_epics_in_session = db.query(EpicConsolidationTemp).filter(EpicConsolidationTemp.session_id == request_id).all()

                # 3. Formata os épicos temporários como tuplas para o construtor de contexto
                temp_epics_context = [
                    (temp.id, temp.temp_epic_title, temp.temp_epic_description, temp.temp_epic_tags)
                    for temp in temp_epics_in_session
                ]

                # 4. Combina e ordena, colocando os temporários (mais recentes) primeiro
                current_session_epics_context_list = sorted(temp_epics_context, key=lambda x: x[0], reverse=True) + final_epics_context
                all_known_epic_ids_in_session = [epic[0] for epic in current_session_epics_context_list]

                if chunk.status == ChunkStatus.COMPLETED:
                    logger.info(f"[DETECTION_LOGIC] Chunk {chunk.id} already COMPLETED, mas reprocessando para nova lógica de consolidação.")
                    chunk.status = ChunkStatus.PENDING
                    chunk.error_message = None

                anonymized_text_for_llm = chunk.chunk_text_original

                if use_anonymization:
                    try:
                        anonymized_text_for_llm = anonymize_text(chunk.chunk_text_original, language)
                        chunk.chunk_text_anonymized = anonymized_text_for_llm
                        log_processing_event(
                            db, request_id, "chunk_anonymized",
                            {"original_preview": chunk.chunk_text_original[:100]+"...", "anonymized_preview": anonymized_text_for_llm[:100]+"...", "language": language},
                            "document_chunk", chunk.id
                        )
                        logger.debug(f"[DETECTION_LOGIC] Chunk {chunk.id} anonymized for LLM (flag was True).")
                    except Exception as anon_err:
                        logger.error(f"[DETECTION_LOGIC] Anonymization failed for chunk {chunk.id}: {anon_err}", exc_info=True)
                        _update_chunk_status_detection(db, chunk.id, ChunkStatus.FAILED, f"Anonymization error: {anon_err}")
                        failed_chunks_count += 1
                        continue
                else:
                    log_processing_event(db, request_id, "anonymization_skipped", {"language": language}, "document_chunk", chunk.id)
                    logger.debug(f"[DETECTION_LOGIC] Anonimization skipped for chunk {chunk.id} (flag was False).")

                try:
                    with db.begin_nested():
                        _update_chunk_status_detection(db, chunk.id, ChunkStatus.PROCESSING_EPICS); db.flush()

                        base_prompt_templates = get_prompt_data_for_task(db, "epic_detection_from_chunk", language, {"chunk_text": "", "epics_context": ""})
                        if not base_prompt_templates: raise ValueError("Base prompt templates for detection not found.")
                        
                        tokens_base_prompt_structure = estimate_tokens(base_prompt_templates["system"] + base_prompt_templates["user"], settings.TOKENIZER_NAME)
                        tokens_current_chunk = estimate_tokens(anonymized_text_for_llm, settings.TOKENIZER_NAME)
                        
                        available_tokens_for_dynamic_context = effective_prompt_token_limit - tokens_base_prompt_structure - tokens_current_chunk

                        epics_context_str, included_ctx_epic_ids = build_dynamic_epic_context_string(
                            current_session_epics_context_list,
                            available_tokens_for_dynamic_context,
                            settings.TOKENIZER_NAME
                        )

                        prompt_format_args = {"chunk_text": anonymized_text_for_llm, "epics_context": epics_context_str}
                        final_prompt_data = get_prompt_data_for_task(db, "epic_detection_from_chunk", language, prompt_format_args)
                        if not final_prompt_data: raise ValueError("Final prompt data could not be constructed with dynamic context.")

                        full_prompt_text_for_llm = final_prompt_data["system"] + final_prompt_data["user"]
                        logger.info(f"[DETECTION_LOGIC] EXACT TEXT for final_prompt_tokens estimation: '{repr(full_prompt_text_for_llm)}'") # Usar repr para ver caracteres especiais
                        final_prompt_tokens = estimate_tokens(full_prompt_text_for_llm, settings.TOKENIZER_NAME)
                        logger.info(f"[DETECTION_LOGIC] final_prompt_tokens calculado: {final_prompt_tokens}")
                        
                        logger.info(f"[DETECTION_LOGIC] Chunk {chunk.id}: Final prompt tokens = {final_prompt_tokens}, Effective limit = {effective_prompt_token_limit}")

                        if final_prompt_tokens > effective_prompt_token_limit:
                            error_msg = f"Token limit critically exceeded ({final_prompt_tokens} > {effective_prompt_token_limit}) for input prompt. Context management failed."
                            log_processing_event(db, request_id, "token_limit_exceeded_detection", {"limit": effective_prompt_token_limit, "actual": final_prompt_tokens}, "document_chunk", chunk.id)
                            logger.error(f"[DETECTION_LOGIC] {error_msg} for chunk {chunk.id}.")
                            raise ValueError(error_msg)
                        
                        log_processing_event(
                            db, request_id, "llm_detection_prompt",
                            {"system_preview": final_prompt_data["system"][:100]+"...", "user_preview": final_prompt_data["user"][:200]+"...", "tokens": final_prompt_tokens},
                            "document_chunk", chunk.id
                        )

                        logger.info(f"[DETECTION_LOGIC] Token check passed for chunk {chunk.id}. Calling LLM.")
                        llm_response_obj = llm_agent.generate_text(final_prompt_data)
                        parsed_llm_data = parse_epic_detection_response(llm_response_obj["text"])
                        
                        # Acumular tokens no Request (TODAS as chamadas)
                        current_prompt_tokens = llm_response_obj.get("prompt_tokens", 0)
                        current_completion_tokens = llm_response_obj.get("completion_tokens", 0)
                        total_detection_prompt_tokens += current_prompt_tokens
                        total_detection_completion_tokens += current_completion_tokens
                        logger.info(f"[DETECTION_LOGIC] Tokens utilizados - Chunk {chunk.id}: {current_prompt_tokens}/{current_completion_tokens}")

                        log_processing_event(
                            db, request_id, "llm_detection_response",
                            {"raw_preview": llm_response_obj["text"][:200]+"...", "parsed_new_count": len(parsed_llm_data.new_epics), "parsed_relevant_count": len(parsed_llm_data.relevant_existing_epic_ids)},
                            "document_chunk", chunk.id
                        )

                        # Processa a resposta do LLM, criando/atualizando épicos temporários e suas associações
                        process_llm_detection_response(
                            db, parsed_llm_data, chunk, request_id
                        )
                        
                        _update_chunk_status_detection(db, chunk.id, ChunkStatus.COMPLETED)
                    
                    db.commit() 
                    logger.info(f"[DETECTION_LOGIC] Chunk {chunk.id} e seus épicos temporários foram commitados.")

                except Exception as e_chunk:
                    logger.error(f"[DETECTION_LOGIC] Error processing chunk {chunk.id}: {e_chunk}", exc_info=True)
                    db.rollback()
                    _update_chunk_status_detection(db, chunk.id, ChunkStatus.FAILED, str(e_chunk))
                    log_processing_event(db, request_id, "chunk_processing_failed", {"error": str(e_chunk)}, "document_chunk", chunk.id)
                    db.commit()
                    failed_chunks_count += 1
            
            db.commit()

            # --- NOVA FASE: CONSOLIDAÇÃO DE ÉPICOS ---
            logger.info(f"[DETECTION_LOGIC] Iniciando fase de consolidação para request_id: {request_id}")
            
            total_consolidation_prompt_tokens = 0
            total_consolidation_completion_tokens = 0
            
            try:
                consolidated_epics, total_consolidation_prompt_tokens, total_consolidation_completion_tokens = _consolidate_detected_epics(db, request_id, llm_agent)
                
                if consolidated_epics:
                    # Somar tokens da detecção e da consolidação
                    final_total_prompt_tokens = total_detection_prompt_tokens + total_consolidation_prompt_tokens
                    final_total_completion_tokens = total_detection_completion_tokens + total_consolidation_completion_tokens
                    
                    newly_created_epics_in_session = _create_final_epics_from_consolidated_list(
                        db, request_id, project_id_int, project_id_obj, consolidated_epics,
                        final_total_prompt_tokens, final_total_completion_tokens
                    )
                    
                    # O ID final é o dos épicos consolidados e criados.
                    final_epic_ids = [epic.id for epic in newly_created_epics_in_session]
                    all_detected_or_associated_epic_ids_for_session.extend(final_epic_ids)
                    logger.info(f"[DETECTION_LOGIC] Consolidação bem-sucedida: {len(final_epic_ids)} épicos finais criados")
                else:
                    logger.warning(f"[DETECTION_LOGIC] A fase de consolidação não retornou épicos para request_id: {request_id}")
                    
            except Exception as consolidation_error:
                logger.error(f"[DETECTION_LOGIC] Falha na consolidação, criando épicos diretamente dos temporários: {consolidation_error}")
                
                # Fallback: criar épicos finais diretamente dos temporários sem consolidação
                # No fallback, usamos apenas os tokens da fase de detecção.
                fallback_epics = _create_final_epics_from_temp_table(
                    db, request_id, project_id_int, project_id_obj,
                    total_detection_prompt_tokens, total_detection_completion_tokens
                )
                
                if fallback_epics:
                    final_epic_ids = [epic.id for epic in fallback_epics]
                    all_detected_or_associated_epic_ids_for_session.extend(final_epic_ids)
                    newly_created_epics_in_session = fallback_epics
                    logger.info(f"[DETECTION_LOGIC] Fallback bem-sucedido: {len(final_epic_ids)} épicos criados diretamente dos temporários")
                else:
                    logger.error(f"[DETECTION_LOGIC] Fallback também falhou - nenhum épico será criado")


            # 5. Conclusão da Sub-Fase 1 e Disparo da Sub-Fase 2
            unique_final_epic_ids_for_enrichment = sorted(list(set(all_detected_or_associated_epic_ids_for_session)))
            # A distribuição de tokens agora é feita dentro das funções `_create_final_...`
            # então não precisamos mais do bloco de distribuição aqui.
            
            if failed_chunks_count > 0:
                error_msg = f"Epic detection completed with {failed_chunks_count} failed chunk(s). Cannot reliably proceed to enrichment for all parts."
                _update_request_status_detection(db, request_id, Status.FAILED, error_msg)
                db.commit()
                log_processing_event(db, request_id, "detection_phase_failed", {"failed_chunks": failed_chunks_count, "error": error_msg})
                _send_catastrophic_failure_notification_detection(request_id, error_msg)
                logger.error(f"[DETECTION_LOGIC] Request {request_id} FAILED overall due to chunk processing errors.")
            else:
                _update_request_status_detection(db, request_id, Status.PROCESSING, "Epic detection phase completed, enrichment pending.")
                if unique_final_epic_ids_for_enrichment:
                    for epic_id_to_mark in unique_final_epic_ids_for_enrichment:
                        epic_obj_to_mark = db.get(Epic, epic_id_to_mark)
                        if epic_obj_to_mark and epic_obj_to_mark.session_id == request_id:
                            epic_obj_to_mark.enrichment_status = EpicEnrichmentStatus.ENRICHMENT_PENDING
                    logger.info(f"[DETECTION_LOGIC] Marked {len(unique_final_epic_ids_for_enrichment)} epics as ENRICHMENT_PENDING for request {request_id}.")
                else:
                    logger.info(f"[DETECTION_LOGIC] No epics detected for request_id: {request_id}. Marking process as complete for detection.")
                    _update_request_status_detection(db, request_id, Status.PROCESSING, "Detection complete; no epics to enrich.")
                
                db.commit()

                from app.workers.tasks import enrich_detected_epics_task
                if enqueue_enrichment_task:
                    enrich_detected_epics_task.delay(
                        request_id=request_id,
                        detected_epic_ids=unique_final_epic_ids_for_enrichment,
                        language=language,
                        perform_anonymization=use_anonymization
                    )
                    log_processing_event(db, request_id, "enrichment_task_enqueued", {"epic_ids_count": len(unique_final_epic_ids_for_enrichment)})
                    logger.info(f"[DETECTION_LOGIC] Enqueued enrichment task for {len(unique_final_epic_ids_for_enrichment)} epics, request_id: {request_id}")
                else:
                    logger.info(f"[DETECTION_LOGIC] Skipped enqueuing enrichment task as per request.")

        except SQLAlchemyError as db_err:
            logger.error(f"[DETECTION_LOGIC] Top-level Database error for request_id {request_id}: {db_err}", exc_info=True)
            db.rollback()
            log_processing_event(db, request_id, "detection_phase_db_error", {"error": str(db_err)})
            with SessionLocal() as db_fail_sess:
                _update_request_status_detection(db_fail_sess, request_id, Status.FAILED, f"DB error in detection: {db_err}")
                db_fail_sess.commit()
            _send_catastrophic_failure_notification_detection(request_id, f"DB error in detection: {db_err}")
        except Exception as e:
            detailed_error_trace = traceback.format_exc()
            logger.error(f"[DETECTION_LOGIC] Top-level unhandled error for request_id {request_id}: {e}\n{detailed_error_trace}")
            db.rollback()
            log_processing_event(db, request_id, "detection_phase_unhandled_error", {"error": str(e), "trace": detailed_error_trace[:1000]})
            with SessionLocal() as db_fail_sess:
                _update_request_status_detection(db_fail_sess, request_id, Status.FAILED, f"Unhandled error in detection: {e}")
                db_fail_sess.commit()
            _send_catastrophic_failure_notification_detection(request_id, f"Unhandled error in detection: {e}")
        finally:
            _mark_temp_epics_as_processed(db, request_id)
            if db: db.close()
    
    return final_epic_ids


# --- Funções Auxiliares para a Fase de Consolidação ---

def _consolidate_detected_epics(db: Session, request_id: str, llm_agent: LLMAgent) -> Tuple[List[Dict[str, Any]], int, int]:
    """
    Busca épicos brutos da tabela temporária, chama o LLM para consolidá-los e retorna a lista limpa
    juntamente com os tokens utilizados.
    """
    try:
        # 1. Buscar e agrupar épicos temporários e seus chunks associados
        temp_epics_query = db.query(
            EpicConsolidationTemp.temp_epic_title,
            EpicConsolidationTemp.temp_epic_description,
            EpicConsolidationTemp.temp_epic_tags,
            EpicConsolidationTemp.associated_chunk_ids
        ).filter(EpicConsolidationTemp.session_id == request_id).all()

        if not temp_epics_query:
            logger.info(f"[CONSOLIDATION] Nenhum épico bruto encontrado para consolidação para request_id: {request_id}")
            return [], 0, 0

        # Agrupa chunks por épico (título + descrição como chave)
        raw_epics_map = {}
        for title, desc, tags, chunk_ids in temp_epics_query:
            # A query agora retorna a lista de IDs diretamente
            epic_key = (title, desc)
            if epic_key not in raw_epics_map:
                raw_epics_map[epic_key] = {
                    "title": title,
                    "description": desc,
                    "tags": tags,
                    "associated_chunk_ids": []
                }
            # Estende a lista de chunks. Usa um set para evitar duplicatas se a lógica anterior falhar.
            raw_epics_map[epic_key]["associated_chunk_ids"].extend(chunk_ids)
            raw_epics_map[epic_key]["associated_chunk_ids"] = list(set(raw_epics_map[epic_key]["associated_chunk_ids"]))
        
        raw_epics_list = list(raw_epics_map.values())
        raw_epics_json = json.dumps(raw_epics_list, indent=2)

        # 2. Chamar o LLM para consolidação
        consolidation_prompt_data = get_prompt_data_for_task(
            db, "epic_consolidation", "pt", {"raw_epics_json_list": raw_epics_json}
        )
        
        if not consolidation_prompt_data:
            raise ValueError("Não foi possível carregar os prompts de consolidação do banco de dados. Acionando fallback.")

        llm_response = llm_agent.generate_text(consolidation_prompt_data)
        
        prompt_tokens = llm_response.get("prompt_tokens", 0)
        completion_tokens = llm_response.get("completion_tokens", 0)
        logger.info(f"[CONSOLIDATION] Tokens utilizados na consolidação: {prompt_tokens}/{completion_tokens}")

        # 3. Parsear a resposta com tratamento de erro
        logger.info(f"[CONSOLIDATION] Resposta do LLM recebida: {llm_response}")
        
        if not llm_response or "text" not in llm_response:
            logger.error("[CONSOLIDATION] Resposta do LLM vazia ou inválida")
            return [], prompt_tokens, completion_tokens
        
        try:
            # Remover markdown code blocks se presentes (```json ... ```)
            response_text = llm_response["text"].strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]  # Remove ```json
            if response_text.startswith("```"):
                response_text = response_text[3:]  # Remove ```
            if response_text.endswith("```"):
                response_text = response_text[:-3]  # Remove ```
            response_text = response_text.strip()
            
            response_data = json.loads(response_text)
            consolidated_epics = response_data.get("consolidated_epics", [])
        except json.JSONDecodeError as e:
            logger.error(f"[CONSOLIDATION] Erro ao fazer parse do JSON da resposta do LLM: {e}")
            logger.error(f"[CONSOLIDATION] Resposta bruta: {llm_response['text']}")
            return [], prompt_tokens, completion_tokens
        
        logger.info(f"[CONSOLIDATION] Consolidação concluída. {len(consolidated_epics)} épicos finais gerados a partir de {len(raw_epics_list)} brutos.")
        return consolidated_epics, prompt_tokens, completion_tokens

    except Exception as e:
        logger.error(f"[CONSOLIDATION] Erro durante a fase de consolidação para request_id {request_id}: {e}", exc_info=True)
        # Em caso de falha na consolidação, podemos optar por prosseguir sem ela ou falhar o processo.
        # Por segurança, vamos falhar para evitar dados de baixa qualidade.
        raise

def _create_final_epics_from_consolidated_list(
    db: Session,
    request_id: str,
    project_id_int: int,
    project_id_obj: Optional[uuid.UUID],
    consolidated_epics: List[Dict[str, Any]],
    total_prompt_tokens: int,
    total_completion_tokens: int
) -> List[Epic]:
    """
    Cria os registros finais nas tabelas `epics` e `artifact_chunks` a partir da lista consolidada.
    Também distribui os tokens acumulados.
    """
    final_epics = []
    
    num_final_epics = len(consolidated_epics)
    if num_final_epics == 0:
        return []

    prompt_tokens_per_epic = total_prompt_tokens // num_final_epics
    completion_tokens_per_epic = total_completion_tokens // num_final_epics
    logger.info(f"[FINAL_EPIC_CREATION] Distribuindo tokens entre {num_final_epics} épicos: PT={prompt_tokens_per_epic}, CT={completion_tokens_per_epic}")

    for epic_data in consolidated_epics:
        new_epic = Epic(
            session_id=request_id,
            team_project_id=project_id_int,
            project_id=project_id_obj,
            title=epic_data["title"],
            description=epic_data["description"],
            tags=epic_data["tags"],
            prompt_tokens=prompt_tokens_per_epic,
            completion_tokens=completion_tokens_per_epic,
            enrichment_status=EpicEnrichmentStatus.INITIAL_DETECTION
        )
        db.add(new_epic)
        db.flush() # Para obter o ID do novo épico

        # Associar os chunks preservados (verificando se existem)
        chunk_ids = epic_data.get("associated_chunk_ids", [])
        valid_chunk_ids = []
        for chunk_id in set(chunk_ids): # Usa set para garantir associações únicas
            # Verificar se o chunk existe e pertence à mesma sessão
            chunk_exists = db.query(DocumentChunk).filter(
                DocumentChunk.id == chunk_id,
                DocumentChunk.session_id == request_id
            ).first()
            
            if chunk_exists:
                assoc = ArtifactChunk(
                    artifact_id=new_epic.id,
                    chunk_id=chunk_id,
                    artifact_type=TaskType.EPIC.value
                )
                db.add(assoc)
                valid_chunk_ids.append(chunk_id)
            else:
                logger.warning(f"[FINAL_EPIC_CREATION] Chunk ID {chunk_id} não encontrado ou não pertence à sessão {request_id}. Pulando associação.")
        
        final_epics.append(new_epic)
        logger.info(f"[FINAL_EPIC_CREATION] Épico final ID {new_epic.id} '{new_epic.title[:30]}' criado com {len(valid_chunk_ids)}/{len(chunk_ids)} chunks válidos associados.")

    db.commit()
    return final_epics

def _create_final_epics_from_temp_table(
    db: Session,
    request_id: str,
    project_id_int: int,
    project_id_obj: Optional[uuid.UUID],
    total_prompt_tokens: int,
    total_completion_tokens: int
) -> List[Epic]:
    """
    Função de fallback: cria épicos finais diretamente da tabela temporária sem consolidação.
    Usada quando a consolidação via LLM falha.
    """
    try:
        # Buscar todos os épicos temporários
        temp_epics_query = db.query(
            EpicConsolidationTemp.temp_epic_title,
            EpicConsolidationTemp.temp_epic_description,
            EpicConsolidationTemp.temp_epic_tags,
            EpicConsolidationTemp.associated_chunk_ids
        ).filter(EpicConsolidationTemp.session_id == request_id).all()

        if not temp_epics_query:
            logger.warning(f"[FALLBACK] Nenhum épico temporário encontrado para request_id: {request_id}")
            return []

        # Agrupar por título e descrição (sem consolidação)
        unique_epics_map = {}
        for title, desc, tags, chunk_ids in temp_epics_query:
            epic_key = (title, desc)
            if epic_key not in unique_epics_map:
                unique_epics_map[epic_key] = {
                    "title": title,
                    "description": desc,
                    "tags": tags,
                    "associated_chunk_ids": []
                }
            unique_epics_map[epic_key]["associated_chunk_ids"].extend(chunk_ids)
            unique_epics_map[epic_key]["associated_chunk_ids"] = list(set(unique_epics_map[epic_key]["associated_chunk_ids"]))

        # Criar épicos finais
        final_epics = []
        
        num_final_epics = len(unique_epics_map)
        if num_final_epics == 0:
            return []
        
        prompt_tokens_per_epic = total_prompt_tokens // num_final_epics
        completion_tokens_per_epic = total_completion_tokens // num_final_epics
        logger.info(f"[FALLBACK] Distribuindo tokens de detecção entre {num_final_epics} épicos: PT={prompt_tokens_per_epic}, CT={completion_tokens_per_epic}")

        for epic_data in unique_epics_map.values():
            new_epic = Epic(
                session_id=request_id,
                team_project_id=project_id_int,
                project_id=project_id_obj,
                title=epic_data["title"],
                description=epic_data["description"],
                tags=epic_data["tags"],
                prompt_tokens=prompt_tokens_per_epic,
                completion_tokens=completion_tokens_per_epic,
                enrichment_status=EpicEnrichmentStatus.INITIAL_DETECTION
            )
            db.add(new_epic)
            db.flush()  # Para obter o ID do novo épico

            # Associar os chunks (verificando se existem)
            chunk_ids = epic_data.get("associated_chunk_ids", [])
            valid_chunk_ids = []
            for chunk_id in set(chunk_ids):  # Usa set para garantir associações únicas
                # Verificar se o chunk existe e pertence à mesma sessão
                chunk_exists = db.query(DocumentChunk).filter(
                    DocumentChunk.id == chunk_id,
                    DocumentChunk.session_id == request_id
                ).first()
                
                if chunk_exists:
                    assoc = ArtifactChunk(
                        artifact_id=new_epic.id,
                        chunk_id=chunk_id,
                        artifact_type=TaskType.EPIC.value
                    )
                    db.add(assoc)
                    valid_chunk_ids.append(chunk_id)
                else:
                    logger.warning(f"[FALLBACK] Chunk ID {chunk_id} não encontrado ou não pertence à sessão {request_id}. Pulando associação.")
            
            final_epics.append(new_epic)
            logger.info(f"[FALLBACK] Épico fallback ID {new_epic.id} '{new_epic.title[:30]}' criado com {len(valid_chunk_ids)}/{len(chunk_ids)} chunks válidos associados.")

        db.commit()
        logger.info(f"[FALLBACK] {len(final_epics)} épicos finais criados via fallback para request_id: {request_id}")
        return final_epics

    except Exception as e:
        logger.error(f"[FALLBACK] Erro ao criar épicos finais via fallback para request_id {request_id}: {e}", exc_info=True)
        db.rollback()
        return []

def _mark_temp_epics_as_processed(db: Session, request_id: str, final_epic_mapping: Dict[int, int] = None):
    """
    Marca todos os registros da tabela temporária como processados para auditoria.
    Mantém os dados para análise posterior, mas marca quando foram processados.
    """
    try:
        from datetime import datetime, timezone
        
        # Marcar todos os registros temporários como processados
        temp_epics = db.query(EpicConsolidationTemp).filter(
            EpicConsolidationTemp.session_id == request_id,
            EpicConsolidationTemp.processed_at.is_(None)
        ).all()
        
        processed_count = 0
        for temp_epic in temp_epics:
            temp_epic.processed_at = datetime.now(timezone.utc)
            
            # Se temos um mapeamento de épicos temporários para finais, associar
            if final_epic_mapping and temp_epic.id in final_epic_mapping:
                temp_epic.final_epic_id = final_epic_mapping[temp_epic.id]
            
            processed_count += 1
        
        db.commit()
        logger.info(f"[AUDIT] {processed_count} registros temporários marcados como processados para request_id: {request_id}")
        logger.info(f"[AUDIT] Dados temporários mantidos para auditoria e análise de qualidade.")
    except Exception as e:
        logger.error(f"[AUDIT] Falha ao marcar registros temporários como processados para request_id {request_id}: {e}", exc_info=True)
        db.rollback()
