"""
Lógica de desduplicação para artefatos gerados.
Identifica e resolve duplicatas usando análise semântica com LLM.
"""

import logging
from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_
from sqlalchemy.exc import SQLAlchemyError
from tenacity import retry, stop_after_attempt, wait_exponential

from app.database import SessionLocal
from app.agents.llm_agent import LLMAgent
from app.models import Epic, TaskType
from app.utils.prompts import get_prompt_data_for_task
from app.utils.event_logger import log_event

logger = logging.getLogger(__name__)


class DeduplicationProcessor:
    """Processador de desduplicação para artefatos."""
    
    def __init__(self, db: Session, language: str = "pt"):
        self.db = db
        self.language = language
        self.llm_agent = LLMAgent()
    
    def process_deduplication(
        self,
        request_id: str,
        artifact_type: str,
        artifact_ids: List[int]
    ) -> Dict[str, Any]:
        """
        Processa desduplicação para um conjunto de artefatos.
        
        Args:
            request_id: ID da requisição de processamento
            artifact_type: Tipo de artefato (apenas 'epic' por enquanto)
            artifact_ids: Lista de IDs dos artefatos a serem verificados
            
        Returns:
            Dict com resultados da desduplicação
        """
        logger.info(f"[DEDUPLICATION] Starting deduplication for {len(artifact_ids)} {artifact_type}s")
        
        try:
            # Validar tipo de artefato
            if artifact_type != "epic":
                raise ValueError(f"Unsupported artifact type: {artifact_type}. Only 'epic' is supported.")
            
            # Obter artefatos do banco
            artifacts = self._get_artifacts(artifact_type, artifact_ids)
            
            if len(artifacts) < 2:
                logger.info(f"[DEDUPLICATION] Only {len(artifacts)} artifacts found, no deduplication needed")
                return {
                    "status": "completed",
                    "duplicates_found": 0,
                    "artifacts_merged": 0,
                    "artifacts_marked_for_review": 0
                }
            
            # Identificar possíveis duplicatas
            duplicate_groups = self._identify_duplicate_groups(artifacts)
            
            if not duplicate_groups:
                logger.info("[DEDUPLICATION] No duplicate groups found")
                return {
                    "status": "completed",
                    "duplicates_found": 0,
                    "artifacts_merged": 0,
                    "artifacts_marked_for_review": 0
                }
            
            # Processar cada grupo de duplicatas
            results = self._process_duplicate_groups(duplicate_groups, artifact_type)
            
            # Logar eventos
            log_event(
                self.db,
                request_id=request_id,
                event_type="deduplication_completed",
                details={
                    "artifact_type": artifact_type,
                    "total_artifacts": len(artifacts),
                    "duplicate_groups": len(duplicate_groups),
                    "results": results
                }
            )
            
            logger.info(f"[DEDUPLICATION] Completed with results: {results}")
            return results
            
        except Exception as e:
            logger.error(f"[DEDUPLICATION] Error during deduplication: {e}", exc_info=True)
            raise
    
    def _get_artifacts(self, artifact_type: str, artifact_ids: List[int]) -> List[Any]:
        """Obtém artefatos do banco de dados."""
        if artifact_type == "epic":
            return self.db.query(Epic).filter(Epic.id.in_(artifact_ids)).all()
        else:
            raise ValueError(f"Unsupported artifact type: {artifact_type}")
    
    def _identify_duplicate_groups(self, artifacts: List[Any]) -> List[List[Any]]:
        """
        Identifica grupos de possíveis duplicatas usando análise semântica.
        
        Args:
            artifacts: Lista de artefatos para análise
            
        Returns:
            Lista de grupos de artefatos que podem ser duplicatas
        """
        duplicate_groups = []
        processed_artifacts = set()
        
        for i, artifact1 in enumerate(artifacts):
            if artifact1.id in processed_artifacts:
                continue
                
            current_group = [artifact1]
            processed_artifacts.add(artifact1.id)
            
            # Comparar com outros artefatos
            for j, artifact2 in enumerate(artifacts[i+1:], i+1):
                if artifact2.id in processed_artifacts:
                    continue
                
                # Verificar similaridade usando LLM
                if self._are_artifacts_similar(artifact1, artifact2):
                    current_group.append(artifact2)
                    processed_artifacts.add(artifact2.id)
            
            # Se encontrou duplicatas, adicionar ao grupo
            if len(current_group) > 1:
                duplicate_groups.append(current_group)
        
        return duplicate_groups
    
    def _are_artifacts_similar(self, artifact1: Any, artifact2: Any) -> bool:
        """
        Verifica se dois artefatos são similares usando LLM.
        
        Args:
            artifact1: Primeiro artefato
            artifact2: Segundo artefato
            
        Returns:
            True se os artefatos são similares, False caso contrário
        """
        try:
            # Preparar dados para comparação
            artifact1_data = {
                "title": artifact1.title,
                "description": getattr(artifact1, 'description', ''),
                "tags": getattr(artifact1, 'tags', [])
            }
            
            artifact2_data = {
                "title": artifact2.title,
                "description": getattr(artifact2, 'description', ''),
                "tags": getattr(artifact2, 'tags', [])
            }
            
            # Obter prompt para análise de similaridade
            prompt_data = get_prompt_data_for_task(
                self.db,
                artifact_type="similarity_analysis",
                language=self.language
            )
            
            # Formatar prompt com dados dos artefatos
            user_prompt = prompt_data["user"].format(
                artifact1_title=artifact1_data["title"],
                artifact1_description=artifact1_data["description"],
                artifact1_tags=", ".join(artifact1_data["tags"]) if artifact1_data["tags"] else "",
                artifact2_title=artifact2_data["title"],
                artifact2_description=artifact2_data["description"],
                artifact2_tags=", ".join(artifact2_data["tags"]) if artifact2_data["tags"] else ""
            )
            
            # Chamar LLM para análise
            response = self.llm_agent.generate_text({
                "system": prompt_data["system"],
                "user": user_prompt,
                "assistant": prompt_data["assistant"]
            })
            
            # Parsear resposta
            import json
            result = json.loads(response["text"])
            
            return result.get("are_similar", False)
            
        except Exception as e:
            logger.error(f"[DEDUPLICATION] Error comparing artifacts: {e}")
            return False
    
    def _process_duplicate_groups(
        self, 
        duplicate_groups: List[List[Any]], 
        artifact_type: str
    ) -> Dict[str, Any]:
        """
        Processa grupos de duplicatas, decidindo se mesclar ou marcar para revisão.
        
        Args:
            duplicate_groups: Lista de grupos de artefatos duplicados
            artifact_type: Tipo de artefato
            
        Returns:
            Dict com resultados do processamento
        """
        artifacts_merged = 0
        artifacts_marked_for_review = 0
        
        for group in duplicate_groups:
            if len(group) == 2:
                # Para pares, tentar mesclar automaticamente
                if self._should_merge_artifacts(group[0], group[1]):
                    self._merge_artifacts(group[0], group[1], artifact_type)
                    artifacts_merged += 1
                else:
                    # Marcar para revisão manual
                    self._mark_for_review(group, artifact_type)
                    artifacts_marked_for_review += len(group)
            else:
                # Para grupos maiores, marcar para revisão manual
                self._mark_for_review(group, artifact_type)
                artifacts_marked_for_review += len(group)
        
        return {
            "status": "completed",
            "duplicates_found": len(duplicate_groups),
            "artifacts_merged": artifacts_merged,
            "artifacts_marked_for_review": artifacts_marked_for_review
        }
    
    def _should_merge_artifacts(self, artifact1: Any, artifact2: Any) -> bool:
        """
        Determina se dois artefatos devem ser mesclados automaticamente.
        
        Args:
            artifact1: Primeiro artefato
            artifact2: Segundo artefato
            
        Returns:
            True se devem ser mesclados, False caso contrário
        """
        try:
            # Obter prompt para decisão de mesclagem
            prompt_data = get_prompt_data_for_task(
                self.db,
                artifact_type="merge_decision",
                language=self.language
            )
            
            # Formatar prompt
            user_prompt = prompt_data["user"].format(
                artifact1_title=artifact1.title,
                artifact1_description=getattr(artifact1, 'description', ''),
                artifact2_title=artifact2.title,
                artifact2_description=getattr(artifact2, 'description', '')
            )
            
            # Chamar LLM
            response = self.llm_agent.generate_text({
                "system": prompt_data["system"],
                "user": user_prompt,
                "assistant": prompt_data["assistant"]
            })
            
            # Parsear resposta
            import json
            result = json.loads(response["text"])
            
            return result.get("should_merge", False)
            
        except Exception as e:
            logger.error(f"[DEDUPLICATION] Error deciding merge: {e}")
            return False
    
    def _merge_artifacts(self, primary: Any, secondary: Any, artifact_type: str):
        """
        Mescla dois artefatos, mantendo o primário e removendo o secundário.
        
        Args:
            primary: Artefato principal (será mantido)
            secondary: Artefato secundário (será removido)
            artifact_type: Tipo de artefato
        """
        try:
            # Obter prompt para mesclagem
            prompt_data = get_prompt_data_for_task(
                self.db,
                artifact_type="artifact_merge",
                language=self.language
            )
            
            # Formatar prompt
            user_prompt = prompt_data["user"].format(
                primary_title=primary.title,
                primary_description=getattr(primary, 'description', ''),
                primary_tags=", ".join(getattr(primary, 'tags', [])) if getattr(primary, 'tags', []) else "",
                secondary_title=secondary.title,
                secondary_description=getattr(secondary, 'description', ''),
                secondary_tags=", ".join(getattr(secondary, 'tags', [])) if getattr(secondary, 'tags', []) else ""
            )
            
            # Chamar LLM para gerar artefato mesclado
            response = self.llm_agent.generate_text({
                "system": prompt_data["system"],
                "user": user_prompt,
                "assistant": prompt_data["assistant"]
            })
            
            # Parsear resposta
            import json
            merged_data = json.loads(response["text"])
            
            # Atualizar artefato primário
            primary.title = merged_data["title"]
            if hasattr(primary, 'description'):
                primary.description = merged_data["description"]
            if hasattr(primary, 'tags'):
                primary.tags = merged_data.get("tags", [])
            
            # Marcar artefato secundário como inativo
            secondary.is_active = False
            
            # Commit das mudanças
            self.db.commit()
            
            logger.info(f"[DEDUPLICATION] Merged {artifact_type} {secondary.id} into {primary.id}")
            
        except Exception as e:
            logger.error(f"[DEDUPLICATION] Error merging artifacts: {e}")
            self.db.rollback()
            raise
    
    def _mark_for_review(self, artifacts: List[Any], artifact_type: str):
        """
        Marca artefatos para revisão manual.
        
        Args:
            artifacts: Lista de artefatos para revisão
            artifact_type: Tipo de artefato
        """
        try:
            # Adicionar flag de revisão (implementar conforme necessário)
            for artifact in artifacts:
                # Por enquanto, apenas logar
                logger.info(f"[DEDUPLICATION] Marked {artifact_type} {artifact.id} for manual review")
            
            # TODO: Implementar sistema de flags de revisão no modelo
            # artifact.needs_review = True
            # artifact.review_reason = "Potential duplicate"
            
        except Exception as e:
            logger.error(f"[DEDUPLICATION] Error marking for review: {e}")
            raise


def process_deduplication_task(
    request_id: str,
    artifact_type: str,
    artifact_ids: List[int],
    language: str = "pt"
):
    """
    Task Celery para processamento de desduplicação.
    
    Args:
        request_id: ID da requisição
        artifact_type: Tipo de artefato
        artifact_ids: Lista de IDs dos artefatos
        language: Idioma para processamento
    """
    
    if not artifact_ids:
        return {"status": "completed", "message": "No artifacts to process."}

    # Mapeamento de tipo de artefato para modelo do banco de dados
    model_map = {
        "epic": Epic,
        # "feature": Feature,
        # Adicione outros modelos aqui conforme necessário
    }
    
    artifact_type_enum = TaskType(artifact_type)
    
    model = model_map.get(artifact_type_enum.value)
    if not model:
        raise ValueError(f"Unsupported artifact type: {artifact_type}")

    db = SessionLocal()
    try:
        processor = DeduplicationProcessor(db, language)
        result = processor.process_deduplication(request_id, artifact_type, artifact_ids)
        
        logger.info(f"[DEDUPLICATION_TASK] Completed for {artifact_type}: {result}")
        return result
        
    except Exception as e:
        logger.error(f"[DEDUPLICATION_TASK] Error: {e}", exc_info=True)
        raise
    finally:
        db.close() 