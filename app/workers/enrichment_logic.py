# preprocess_service/app/workers/enrichment_logic.py

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.database import SessionLocal
from app.models import (
    Request, DocumentChunk, ArtifactChunk, Epic,
    Status, EpicEnrichmentStatus, TaskType
)
from app.agents.llm_agent import LLMAgent
from app.utils.parsers import parse_epic_enrichment_response
from app.core.config import settings
from app.utils.rabbitmq import RabbitMQProducer
from app.utils.logger import setup_logger
from app.utils.prompts import get_prompt_data_for_task
from app.utils.estimators import estimate_tokens, get_tokenizer
from app.utils.anonymizer import anonymize_text
from app.utils.event_logger import log_processing_event

import uuid
from datetime import datetime, timezone
import traceback
from typing import List, Dict, Optional, Tuple, Any

logger = setup_logger(__name__)

# --- Funções Auxiliares de Status e Notificação (Completas e Consistentes) ---
def _update_request_status_enrichment(db: Session, request_id: str, status: Status, error_message: str | None = None):
    try:
        req = db.query(Request).filter(Request.request_id == request_id).with_for_update().first()
        if req:
            req.status = status.value
            req.error_message = error_message
            req.updated_at = datetime.now(timezone.utc)
            logger.info(f"[ENRICH_LOGIC] Request {request_id} status set to {status.value}")
        else:
            logger.warning(f"[ENRICHMENT_LOGIC] Request {request_id} not found for status update.")
    except Exception as e:
        logger.error(f"[ENRICHMENT_LOGIC] Failed to set Request status for {request_id}: {e}", exc_info=True)
        raise

def _update_epic_enrichment_status(db: Session, epic_to_update: Epic, status: EpicEnrichmentStatus, error_message: str | None = None):
    try:
        epic_to_update.enrichment_status = status
        if status == EpicEnrichmentStatus.ENRICHMENT_FAILED and error_message:
             current_feedback = epic_to_update.feedback or ""
             epic_to_update.feedback = f"{current_feedback}\nEnrichment Error: {error_message}".strip()
        epic_to_update.updated_at = datetime.now(timezone.utc)
        logger.info(f"[ENRICHMENT_LOGIC] Epic {epic_to_update.id} enrichment_status set to {status.value}")
    except Exception as e:
        logger.error(f"[ENRICHMENT_LOGIC] Failed to set Epic enrichment_status for {epic_to_update.id}: {e}", exc_info=True)
        raise

def _send_final_notification(request_id: str, status_val: str, final_epic_ids: List[int], error_message: str | None): # Nome genérico
    producer = None
    try:
        producer = RabbitMQProducer()
        
        # Buscar informações adicionais do request para padronizar a notificação
        with SessionLocal() as db:
            from app.models import Request
            preprocessing_request = db.query(Request).filter(Request.request_id == request_id).first()
            
            if preprocessing_request:
                message = {
                    "request_id": request_id, 
                    "status": status_val, 
                    "project_id": str(preprocessing_request.project_id) if preprocessing_request.project_id else None,
                    "parent": None,
                    "parent_type": None,
                    "task_type": "epic_detection",
                    "item_ids": final_epic_ids,
                    "error_message": error_message,
                    # --- Campos disponíveis na tabela Request ---
                    "platform": preprocessing_request.platform
                }
            else:
                # Fallback caso não encontre o request
                message = {
                    "request_id": request_id, 
                    "status": status_val, 
                    "project_id": None,
                    "parent": None,
                    "parent_type": None,
                    "task_type": "epic_detection",
                    "item_ids": final_epic_ids,
                    "error_message": error_message,
                    # --- Novos Campos com valores padrão ---
                    "is_reprocessing": False,
                    "platform": None
                }
        
        logger.info(f"[ENRICHMENT_LOGIC] Enviando notificação final: {message}")
        producer.publish(message=message, queue_name=settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE)
        logger.info(f"[ENRICHMENT_LOGIC] Final notification sent for request_id {request_id}, status {status_val}")
    except Exception as e:
        logger.error(f"[ENRICHMENT_LOGIC] Failed to send final notification for {request_id}: {e}", exc_info=True)
    finally:
        if producer: producer.close()


# --- Sub-funções para a Lógica de Enriquecimento de UM Épico ---
def _get_all_chunk_texts_for_epic(db: Session, epic_id: int, request_id: str) -> List[Tuple[int, str]]:
    """Coleta todos os textos originais dos chunks associados a um Épico, em ordem, com seus IDs."""
    chunk_rows = db.query(DocumentChunk.id, DocumentChunk.chunk_text_original, DocumentChunk.chunk_index)\
        .join(ArtifactChunk, ArtifactChunk.chunk_id == DocumentChunk.id)\
        .filter(ArtifactChunk.artifact_id == epic_id,
                ArtifactChunk.artifact_type == TaskType.EPIC.value,
                DocumentChunk.session_id == request_id)\
        .order_by(DocumentChunk.chunk_index)\
        .all()
    if not chunk_rows:
        logger.warning(f"[ENRICH_HELPER] No chunk texts found for Epic {epic_id} in request {request_id}.")
        return []
    return [(row[0], row[1]) for row in chunk_rows]


def _prepare_and_validate_enrichment_prompt(
    db: Session, language: str, consolidated_text_for_batch: str, current_epic: Epic, request_id: str
) -> Optional[Dict[str, str]]:
    logger.debug(f"[ENRICH_HELPER] Preparing enrichment prompt for Epic ID {current_epic.id}, Lang: {language}")
    
    # Buscar outros épicos do mesmo request_id para contexto de delimitação
    other_epics = db.query(Epic).filter(
        Epic.session_id == request_id,
        Epic.id != current_epic.id
    ).all()
    
    # Formatar contexto dos outros épicos
    other_epics_context = []
    for epic in other_epics:
        other_epics_context.append(f"- Epic ID {epic.id}: {epic.title} (Tags: {', '.join(epic.tags or [])})")
    
    other_epics_context_str = "\n".join(other_epics_context) if other_epics_context else "Nenhum outro épico detectado nesta sessão."
    
    prompt_format_args = {
        "consolidated_epic_context": consolidated_text_for_batch,
        "current_epic_title": current_epic.title or "N/A",
        "current_epic_description": current_epic.description or "Nenhuma descrição anterior.",
        "current_epic_tags": ", ".join(current_epic.tags or []) if current_epic.tags else "Nenhuma tag anterior.",
        "other_epics_context": other_epics_context_str
    }
    
    prompt_data = get_prompt_data_for_task(db, "epic_enrichment", language, prompt_format_args)
    if not prompt_data:
        log_processing_event(db, request_id, "enrichment_prompt_template_missing_for_batch", 
                             {"language": language, "artifact_type": "epic_enrichment"}, "epic", current_epic.id)
        return None 

    full_prompt_text = prompt_data["system"] + prompt_data["user"]
    current_prompt_tokens = estimate_tokens(full_prompt_text, settings.TOKENIZER_NAME)
    
    effective_limit = settings.MAX_TOKENS_INPUT_ENRICHMENT - settings.MAX_TOKENS_OUTPUT_ENRICHMENT - 150 
    logger.info(f"[ENRICH_HELPER] Epic {current_epic.id}: Tokens for enrichment batch prompt = {current_prompt_tokens}, Effective limit = {effective_limit}")

    if current_prompt_tokens > effective_limit:
        error_msg = (
            f"Token limit exceeded ({current_prompt_tokens} > {effective_limit}) for enrichment of Epic {current_epic.id}. "
            "Consolidated text + templates + current epic state are too large AFTER batching logic."
        )
        log_processing_event(db, request_id, "token_limit_exceeded_enrichment_batch_final_check", 
                             {"limit": effective_limit, "actual": current_prompt_tokens, "consolidated_batch_len": len(consolidated_text_for_batch)}, 
                             "epic", current_epic.id)
        raise ValueError(error_msg) 
    
    log_processing_event(db, request_id, "llm_enrichment_batch_prompt_sent", 
                         {"epic_id": current_epic.id, "tokens": current_prompt_tokens, "user_preview": prompt_data["user"][:200]+"...", "batch_chunk_count": consolidated_text_for_batch.count("[CHUNK_INFO]") +1 if "[CHUNK_INFO]" in consolidated_text_for_batch else 1})
    return prompt_data


def _call_llm_and_update_epic_object(
    db: Session, llm_agent: LLMAgent, epic_to_enrich: Epic, prompt_data: Dict[str, str], request_id: str, sub_batch_num: int
):
    logger.debug(f"[ENRICH_HELPER] Calling LLM for Epic {epic_to_enrich.id}, sub-batch {sub_batch_num}.")
    llm_response_obj = llm_agent.generate_text(prompt_data)
    
    prompt_tokens = llm_response_obj.get("prompt_tokens", 0)
    completion_tokens = llm_response_obj.get("completion_tokens", 0)
    logger.info(f"[ENRICHMENT_LOGIC] Tokens utilizados - Epic {epic_to_enrich.id}, Batch {sub_batch_num}: {prompt_tokens}/{completion_tokens}")

    parsed_enriched_data = parse_epic_enrichment_response(llm_response_obj["text"])

    log_processing_event(db, request_id, "llm_enrichment_batch_response_received", 
                         {"epic_id": epic_to_enrich.id, "sub_batch": sub_batch_num, "parsed_title_preview": parsed_enriched_data.title[:50]+"...",
                          "prompt_tokens_used": prompt_tokens, "completion_tokens_used": completion_tokens})

    epic_to_enrich.title = parsed_enriched_data.title
    epic_to_enrich.description = parsed_enriched_data.description
    epic_to_enrich.tags = parsed_enriched_data.tags
    epic_to_enrich.prompt_tokens = (epic_to_enrich.prompt_tokens or 0) + prompt_tokens
    epic_to_enrich.completion_tokens = (epic_to_enrich.completion_tokens or 0) + completion_tokens
    epic_to_enrich.version += 1
    epic_to_enrich.updated_at = datetime.now(timezone.utc)
    logger.info(f"[ENRICH_HELPER] Epic {epic_to_enrich.id} object updated in session after batch {sub_batch_num}.")


def _enrich_epic_incrementally(
    db: Session,
    llm_agent: LLMAgent,
    epic_to_enrich: Epic,
    all_original_chunks_with_ids: List[Tuple[int, str]],
    language: str,
    use_anonymization: bool,
    request_id: str
) -> bool:
    logger.info(f"[ENRICH_HELPER] Starting batch-controlled enrichment for Epic ID: {epic_to_enrich.id}. Total chunks: {len(all_original_chunks_with_ids)}")

    processed_chunks_count = 0
    num_batches = (len(all_original_chunks_with_ids) + settings.MAX_CHUNKS_PER_ENRICHMENT_BATCH - 1) // settings.MAX_CHUNKS_PER_ENRICHMENT_BATCH
    
    for i in range(num_batches):
        batch_num = i + 1
        start_index = i * settings.MAX_CHUNKS_PER_ENRICHMENT_BATCH
        end_index = start_index + settings.MAX_CHUNKS_PER_ENRICHMENT_BATCH
        current_batch_chunks = all_original_chunks_with_ids[start_index:end_index]
        
        logger.info(f"[ENRICH_HELPER] Processing Batch {batch_num}/{num_batches} for Epic {epic_to_enrich.id}, with {len(current_batch_chunks)} chunks.")

        try:
            # 1. Anonymize and consolidate chunk texts for the current batch
            batch_chunk_texts = []
            for chunk_id, chunk_text in current_batch_chunks:
                text_for_llm = anonymize_text(chunk_text, language) if use_anonymization else chunk_text
                batch_chunk_texts.append(text_for_llm)
            
            consolidated_batch_text = "\n\n---\n[CHUNK_INFO]\n---\n".join(batch_chunk_texts)

            # 2. Prepare and validate the prompt for this specific batch
            prompt_data_for_batch = _prepare_and_validate_enrichment_prompt(
                db, language, consolidated_batch_text, epic_to_enrich, request_id
            )

            if not prompt_data_for_batch:
                logger.error(f"Failed to prepare prompt for Epic {epic_to_enrich.id}, Batch {batch_num}. Skipping batch.")
                log_processing_event(db, request_id, "enrichment_batch_failed", {"reason": "Prompt preparation failed"}, "epic", epic_to_enrich.id)
                continue

            # 3. Call LLM and update the epic object in the session (description is iteratively updated)
            _call_llm_and_update_epic_object(db, llm_agent, epic_to_enrich, prompt_data_for_batch, request_id, batch_num)
            
            processed_chunks_count += len(current_batch_chunks)
            db.commit() # Commit transaction for this successful batch
            logger.info(f"[ENRICH_HELPER] Epic {epic_to_enrich.id} (Batch {batch_num}) state committed.")

        except ValueError as ve: # Catch token limit errors from preparation
            logger.error(f"Token limit error for Epic {epic_to_enrich.id}, Batch {batch_num}: {ve}. Skipping batch and continuing.")
            epic_to_enrich.feedback = (epic_to_enrich.feedback or "") + f"\nWarning: Batch {batch_num} skipped due to excessive token size."
            db.commit()
            continue # Try the next batch
        except Exception as e_batch:
            logger.error(f"Failed to process Batch {batch_num} for Epic {epic_to_enrich.id}: {e_batch}", exc_info=True)
            db.rollback()
            # Log error but try to continue with the next batch if possible
            epic_to_enrich.feedback = (epic_to_enrich.feedback or "") + f"\nError: Batch {batch_num} failed processing."
            db.commit()
            continue

    logger.info(f"Finished enrichment for Epic {epic_to_enrich.id}. Processed {processed_chunks_count}/{len(all_original_chunks_with_ids)} chunks across {num_batches} batches.")
    return processed_chunks_count == len(all_original_chunks_with_ids)


# --- Lógica Principal da Sub-Fase 2: Orquestrador de Enriquecimento (como antes, mas chamando a nova _enrich_epic_incrementally) ---
def process_epic_enrichment_phase_logic(
    request_id: str,
    detected_epic_ids: List[int],
    language: str,
    use_anonymization: bool
):
    logger.info(f"[ENRICHMENT_LOGIC] Orchestrator started for request_id: {request_id} with {len(detected_epic_ids)} epic(s).")
    if not detected_epic_ids:
        with SessionLocal() as db_no_epics: _update_request_status_enrichment(db_no_epics, request_id, Status.COMPLETED, "No epics for enrichment."); db_no_epics.commit()
        _send_final_notification(request_id, Status.COMPLETED.value, [], "No epics for enrichment.")
        return

    successfully_enriched_count = 0
    failed_enrichment_count = 0
    epic_error_messages = [] 
    final_status_for_request = Status.COMPLETED

    with SessionLocal() as db:
        try:
            log_processing_event(db, request_id, "enrichment_phase_orchestrator_started", {"epic_ids_count": len(detected_epic_ids)})
            db.flush()

            for epic_id in detected_epic_ids:
                epic_to_enrich = db.query(Epic).filter(Epic.id == epic_id, Epic.session_id == request_id).with_for_update().first()
                if not epic_to_enrich or epic_to_enrich.enrichment_status == EpicEnrichmentStatus.ENRICHED:
                    if not epic_to_enrich: logger.warning(f"Epic {epic_id} not found. Skipping."); epic_error_messages.append(f"E{epic_id}:NotFound"); failed_enrichment_count+=1
                    else: logger.info(f"Epic {epic_id} already enriched. Skipping."); successfully_enriched_count +=1
                    continue
                
                _update_epic_enrichment_status(db, epic_to_enrich, EpicEnrichmentStatus.ENRICHMENT_PENDING)

                try:
                    all_original_chunks_with_ids = _get_all_chunk_texts_for_epic(db, epic_id, request_id)
                    if not all_original_chunks_with_ids:
                        raise ValueError("No chunks associated for enrichment.")

                    all_batches_succeeded = _enrich_epic_incrementally(
                        db, LLMAgent(), epic_to_enrich, all_original_chunks_with_ids,
                        language, use_anonymization, request_id
                    )

                    if all_batches_succeeded:
                        _update_epic_enrichment_status(db, epic_to_enrich, EpicEnrichmentStatus.ENRICHED)
                        successfully_enriched_count += 1
                    else:
                        if epic_to_enrich.enrichment_status != EpicEnrichmentStatus.ENRICHMENT_FAILED:
                           _update_epic_enrichment_status(db, epic_to_enrich, EpicEnrichmentStatus.ENRICHMENT_FAILED, "Failed during incremental batch processing or some chunks skipped.")
                        failed_enrichment_count += 1
                        epic_error_messages.append(f"E{epic_id}:BatchOrChunkSizeFail")
                    
                    db.commit()

                except Exception as e_one_epic:
                    logger.error(f"Error processing Epic ID {epic_id} for enrichment: {e_one_epic}", exc_info=True)
                    db.rollback() 
                    epic_to_fail_again = db.query(Epic).filter(Epic.id == epic_id).with_for_update().first()
                    if epic_to_fail_again:
                         _update_epic_enrichment_status(db, epic_to_fail_again, EpicEnrichmentStatus.ENRICHMENT_FAILED, str(e_one_epic))
                         db.commit()
                    failed_enrichment_count += 1
                    epic_error_messages.append(f"E{epic_id}:{str(e_one_epic)[:50]}")
            
            final_status_for_request = Status.FAILED if failed_enrichment_count > 0 else Status.COMPLETED
            error_summary = "; ".join(epic_error_messages) if epic_error_messages else None
            _update_request_status_enrichment(db, request_id, final_status_for_request, error_summary)
            log_processing_event(db, request_id, "enrichment_phase_orchestrator_completed", {"status": final_status_for_request.value})
            db.commit()

        except Exception as e_main:
            logger.error(f"Critical error in enrichment orchestrator for {request_id}: {e_main}", exc_info=True)
            db.rollback()
            final_status_for_request = Status.FAILED
            error_summary = f"Critical orchestrator error: {e_main}"
            with SessionLocal() as db_fail: 
                log_processing_event(db_fail, request_id, "enrichment_orchestrator_critical_error", {"error": str(e_main)})
                _update_request_status_enrichment(db_fail, request_id, final_status_for_request, error_summary); db_fail.commit()
    
    _send_final_notification(request_id, final_status_for_request.value, detected_epic_ids, error_summary)
    logger.info(f"[ENRICHMENT_LOGIC] Orchestrator finished for {request_id}. Overall status: {final_status_for_request.value}")
