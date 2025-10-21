"""
Utilitários para gerenciamento de prompts do banco de dados
"""

from sqlalchemy.orm import Session
from typing import Dict, Optional, List
import logging
import difflib
from collections import Counter
import re
import math
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

def get_prompt_data_for_task(
    db: Session,
    template_artifact_type: str,
    language: str = "pt",
    format_args: Optional[Dict[str, str]] = None
) -> Dict[str, str]:
    """
    Busca prompts do banco de dados para um tipo de artefato específico
    
    Args:
        db: Sessão do banco de dados
        template_artifact_type: Tipo do artefato (epic, feature, user_story, etc.)
        language: Código do idioma (português -> pt, inglês -> en, espanhol -> es)
        format_args: Argumentos para formatação dos prompts (ex: user_input, contexto_extra)
    
    Returns:
        Dicionário com system, user, assistant e user_input formatados
    """
    try:
        # Mapear idiomas para códigos do banco
        language_mapping = {
            "português": "pt",
            "inglês": "en", 
            "espanhol": "es",
            "pt": "pt",
            "en": "en",
            "es": "es"
        }
        
        language_code = language_mapping.get(language, "pt")
        
        # Buscar prompts do banco
        from app.models import PromptTemplate
        
        prompts = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == template_artifact_type,
            PromptTemplate.language_code == language_code,
            PromptTemplate.is_active == True
        ).all()
        
        if not prompts:
            raise ValueError(f"Nenhum prompt encontrado para {template_artifact_type} em {language} (código: {language_code})")
        
        # Organizar prompts por tipo
        prompt_data = {}
        for prompt in prompts:
            prompt_data[prompt.prompt_type] = prompt.content
        
        # Verificar se temos todos os prompts necessários
        required_types = ["system", "user", "assistant"]
        missing_types = [t for t in required_types if t not in prompt_data]
        if missing_types:
            raise ValueError(f"Prompts faltando para {template_artifact_type}: {missing_types}")
        
        # Preparar user_input (já vem formatado como JSON estruturado)
        user_input = format_args.get("user_input", "") if format_args else ""
        
        # Formatar prompts com argumentos
        formatted_prompts = {}
        for prompt_type, content in prompt_data.items():
            if prompt_type == "user" and "{user_input}" in content:
                # Substituir {user_input} no prompt user
                formatted_content = content.replace("{user_input}", user_input)
            elif "{language}" in content:
                # Substituir {language} se presente
                formatted_content = content.replace("{language}", language)
            elif "{type_test}" in content and format_args and "type_test" in format_args:
                # Substituir {type_test} se presente
                formatted_content = content.replace("{type_test}", format_args["type_test"])
            else:
                formatted_content = content
            
            formatted_prompts[prompt_type] = formatted_content
        
        logger.info(f"✅ Prompts carregados para {template_artifact_type} em {language}")
        return formatted_prompts
        
    except Exception as e:
        logger.error(f"❌ Erro ao buscar prompts para {template_artifact_type}: {e}")
        raise

def get_most_similar_chunks(epic_title: str, epic_description: str, db: Session, max_chunks: int = 2) -> List[str]:
    """
    Seleciona chunks usando múltiplas técnicas de similaridade
    Fallback robusto para garantir sempre retorno
    """
    try:
        from app.models import DocumentChunk
        
        logger.info(f"🔍 [SIMILARITY SEARCH] Iniciando busca por similaridade para épico: '{epic_title}'")
        print(f"🔍 [SIMILARITY SEARCH] Iniciando busca por similaridade para épico: '{epic_title}'")
        
        # 1. Preparar texto do épico
        epic_text = f"{epic_title} {epic_description}".lower()
        epic_text = re.sub(r'[^\w\s]', ' ', epic_text)
        epic_words = set(epic_text.split())
        
        # 2. Buscar chunks disponíveis
        all_chunks = db.query(DocumentChunk).all()
        
        logger.info(f"📊 [SIMILARITY SEARCH] Total de chunks disponíveis: {len(all_chunks)}")
        print(f"📊 [SIMILARITY SEARCH] Total de chunks disponíveis: {len(all_chunks)}")
        
        if not all_chunks:
            logger.warning("⚠️ [SIMILARITY SEARCH] Nenhum chunk disponível no banco de dados")
            print("⚠️ [SIMILARITY SEARCH] Nenhum chunk disponível no banco de dados")
            return []  # Sem chunks disponíveis
        
        chunk_scores = []
        
        for chunk in all_chunks:
            chunk_text = chunk.chunk_text_original.lower()
            chunk_text = re.sub(r'[^\w\s]', ' ', chunk_text)
            chunk_words = set(chunk_text.split())
            
            # TÉCNICA 1: Similaridade de Cosseno (peso 60%)
            if epic_words and chunk_words:
                # Calcular frequência de palavras
                epic_freq = Counter(epic_words)
                chunk_freq = Counter(chunk_words)
                
                # Calcular cosseno
                dot_product = sum(epic_freq[word] * chunk_freq[word] for word in epic_words.intersection(chunk_words))
                epic_magnitude = math.sqrt(sum(freq**2 for freq in epic_freq.values()))
                chunk_magnitude = math.sqrt(sum(freq**2 for freq in chunk_freq.values()))
                
                cosine_similarity = dot_product / (epic_magnitude * chunk_magnitude) if epic_magnitude and chunk_magnitude else 0
            else:
                cosine_similarity = 0
            
            # TÉCNICA 2: Jaccard Similarity (peso 40%)
            if epic_words and chunk_words:
                intersection = len(epic_words.intersection(chunk_words))
                union = len(epic_words.union(chunk_words))
                jaccard_similarity = intersection / union if union > 0 else 0
            else:
                jaccard_similarity = 0
            
            # Score final ponderado (Híbrido Otimizado: Cosseno + Jaccard)
            final_score = (cosine_similarity * 0.6) + (jaccard_similarity * 0.4)
            
            chunk_scores.append((chunk, final_score))
        
        # 3. Ordenar por score
        chunk_scores.sort(key=lambda x: x[1], reverse=True)
        
        # 4. FALLBACK: Se nenhum chunk tem score > 0, retornar os mais recentes
        if not chunk_scores or chunk_scores[0][1] == 0:
            # Retornar chunks mais recentes como fallback
            recent_chunks = sorted(all_chunks, key=lambda x: x.id, reverse=True)[:max_chunks]
            logger.info(f"🔄 [SIMILARITY SEARCH] Fallback: Usando chunks mais recentes (IDs): {[chunk.id for chunk in recent_chunks]}")
            return [chunk.chunk_text_original for chunk in recent_chunks]
        
        # 5. Retornar chunks com melhor score
        selected_chunks = [chunk.chunk_text_original for chunk, score in chunk_scores[:max_chunks]]
        selected_ids = [chunk.id for chunk, score in chunk_scores[:max_chunks]]
        selected_scores = [score for chunk, score in chunk_scores[:max_chunks]]
        
        logger.info(f"✅ [SIMILARITY SEARCH] Chunks selecionados por similaridade (IDs): {selected_ids}")
        logger.info(f"📊 [SIMILARITY SEARCH] Scores de similaridade: {[f'{score:.3f}' for score in selected_scores]}")
        print(f"✅ [SIMILARITY SEARCH] Chunks selecionados por similaridade (IDs): {selected_ids}")
        print(f"📊 [SIMILARITY SEARCH] Scores de similaridade: {[f'{score:.3f}' for score in selected_scores]}")
        
        return selected_chunks
        
    except Exception as e:
        logger.error(f"❌ Erro ao buscar chunks similares: {e}", exc_info=True)
        return []

def calculate_chunk_epic_similarity(chunk_text: str, epic_title: str, epic_description: str) -> float:
    """
    Calcula similaridade entre um chunk e um épico usando híbrido otimizado (Cosseno + Jaccard).
    Retorna score entre 0.0 e 1.0.
    """
    try:
        import re
        from collections import Counter
        import math
        
        # Combinar título e descrição do épico
        epic_text = f"{epic_title} {epic_description}".lower()
        chunk_text_lower = chunk_text.lower()
        
        # Limpar textos (remover caracteres especiais, espaços extras)
        epic_clean = re.sub(r'[^\w\s]', ' ', epic_text)
        chunk_clean = re.sub(r'[^\w\s]', ' ', chunk_text_lower)
        
        # Remover espaços extras
        epic_clean = re.sub(r'\s+', ' ', epic_clean).strip()
        chunk_clean = re.sub(r'\s+', ' ', chunk_clean).strip()
        
        # Converter para conjuntos de palavras
        epic_words = set(epic_clean.split())
        chunk_words = set(chunk_clean.split())
        
        # TÉCNICA 1: Similaridade de Cosseno (peso 60%)
        if epic_words and chunk_words:
            # Calcular frequência de palavras
            epic_freq = Counter(epic_words)
            chunk_freq = Counter(chunk_words)
            
            # Calcular cosseno
            dot_product = sum(epic_freq[word] * chunk_freq[word] for word in epic_words.intersection(chunk_words))
            epic_magnitude = math.sqrt(sum(freq**2 for freq in epic_freq.values()))
            chunk_magnitude = math.sqrt(sum(freq**2 for freq in chunk_freq.values()))
            
            cosine_similarity = dot_product / (epic_magnitude * chunk_magnitude) if epic_magnitude and chunk_magnitude else 0
        else:
            cosine_similarity = 0
        
        # TÉCNICA 2: Jaccard Similarity (peso 40%)
        if epic_words and chunk_words:
            intersection = len(epic_words.intersection(chunk_words))
            union = len(epic_words.union(chunk_words))
            jaccard_similarity = intersection / union if union > 0 else 0
        else:
            jaccard_similarity = 0
        
        # Score final ponderado (Híbrido Otimizado: Cosseno + Jaccard)
        final_score = (cosine_similarity * 0.6) + (jaccard_similarity * 0.4)
        
        # Aplicar boost para títulos similares (generalizado)
        if epic_title.lower() in chunk_clean or any(word in chunk_clean for word in epic_title.lower().split()):
            final_score = min(1.0, final_score + 0.1)  # Boost reduzido para evitar inflação
        
        return final_score
        
    except Exception as e:
        logger.error(f"Erro ao calcular similaridade: {e}")
        return 0.5  # Score neutro em caso de erro

def get_sibling_epics(epic_id: int, db: Session) -> List[str]:
    """Busca os títulos de todos os épicos irmãos (mesma sessão)."""
    try:
        from app.models import Epic
        
        target_epic = db.query(Epic.session_id).filter(Epic.id == epic_id).first()
        if not target_epic or not target_epic.session_id:
            logger.warning(f"Não foi possível encontrar a sessão para o épico ID {epic_id}. Não será possível buscar irmãos.")
            return []

        session_id = target_epic.session_id
        
        sibling_epics = db.query(Epic.title).filter(
            Epic.session_id == session_id,
            Epic.id != epic_id,
            Epic.is_active == True
        ).all()
        
        sibling_titles = [epic.title for epic in sibling_epics]
        logger.info(f"[SIBLING CONTEXT] Encontrados {len(sibling_titles)} épicos irmãos para o épico {epic_id}.")
        return sibling_titles
        
    except Exception as e:
        logger.error(f"Erro ao buscar épicos irmãos para o épico {epic_id}: {e}", exc_info=True)
        return []

def get_optimal_chunks_for_features(epic_id: int, db: Session) -> List[str]:
    """
    Estratégia inteligente para seleção de chunks para features
    Prioriza chunks associados, fallback para similaridade
    """
    try:
        from app.models import DocumentChunk, Epic, ArtifactChunk

        # --- LÓGICA CORRIGIDA ---
        # A associação é Muitos-para-Muitos através da tabela ArtifactChunk.
        # 1. PRIMEIRO: Buscar chunks associados através da tabela de associação.
        associated_chunks = db.query(DocumentChunk).join(
            ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
        ).filter(
            ArtifactChunk.artifact_id == epic_id,
            ArtifactChunk.artifact_type == 'epic'
        ).all()

        if len(associated_chunks) >= 2:
            # Temos chunks suficientes associados, calcular scores individuais
            logger.info(f"[CHUNK SELECTION] Encontrados {len(associated_chunks)} chunks associados ao épico {epic_id}")
            
            # Buscar épico para calcular similaridade
            epic = db.query(Epic).filter(Epic.id == epic_id).first()
            if not epic:
                # Fallback: usar os 2 primeiros se não conseguir buscar o épico
                selected_chunks = [chunk.chunk_text_original for chunk in associated_chunks[:2]]
                return selected_chunks
            
            # Calcular scores individuais para cada chunk associado
            logger.info(f"[CHUNK SELECTION] Calculando scores individuais para {len(associated_chunks)} chunks...")
            chunk_scores = []
            
            for chunk in associated_chunks:
                # Calcular similaridade individual entre chunk e épico
                score = calculate_chunk_epic_similarity(chunk.chunk_text_original, epic.title, epic.description)
                chunk_scores.append((chunk, score))
                logger.info(f"[CHUNK SELECTION] Chunk ID {chunk.id} (índice {chunk.chunk_index}) - Score: {score:.3f}")
            
            # Ordenar por score (maior primeiro) e em caso de empate, por ordem de criação
            chunk_scores.sort(key=lambda x: (x[1], -x[0].id), reverse=True)
            best_chunks = chunk_scores[:2]
            
            logger.info(f"[CHUNK SELECTION] Chunks selecionados por score:")
            for i, (chunk, score) in enumerate(best_chunks, 1):
                logger.info(f"[CHUNK SELECTION] Chunk {i}: ID {chunk.id} (índice {chunk.chunk_index}) - Score: {score:.3f}")
            
            selected_chunks = [chunk.chunk_text_original for chunk, score in best_chunks]
            return selected_chunks
        
        # 2. SEGUNDO: Se temos 1 chunk associado, buscar 1 similar para complementar.
        epic = db.query(Epic).filter(Epic.id == epic_id).first()
        if not epic:
            return [c.chunk_text_original for c in associated_chunks] # Retorna o que tiver

        if len(associated_chunks) == 1:
            logger.info(f"[CHUNK SELECTION] Apenas 1 chunk associado ao épico {epic_id}, buscando 1 similar")
            logger.info(f"[CHUNK SELECTION] Chunk associado: ID {associated_chunks[0].id} (índice {associated_chunks[0].chunk_index})")
            similar_chunks = get_most_similar_chunks(
                epic.title, 
                epic.description, 
                db,
                max_chunks=1
            )
            if similar_chunks:
                logger.info(f"[CHUNK SELECTION] Chunk similar encontrado e adicionado")
            final_chunks = [associated_chunks[0].chunk_text_original] + similar_chunks
            return final_chunks
        
        # 3. TERCEIRO: Nenhum chunk associado, buscar 2 por similaridade.
        logger.info(f"[CHUNK SELECTION] Nenhum chunk associado ao épico {epic_id}, buscando 2 por similaridade")
        similar_chunks = get_most_similar_chunks(epic.title, epic.description, db, max_chunks=2)
        logger.info(f"[CHUNK SELECTION] {len(similar_chunks)} chunks similares encontrados")
        return similar_chunks
        
    except Exception as e:
        logger.error(f"Erro ao buscar chunks otimizados para features: {e}", exc_info=True)
        return []

def build_optimized_context_for_features(epic_id: int, db: Session, contexto_extra: Optional[str] = None) -> str:
    """
    Constrói contexto otimizado para geração de features
    Retorna JSON estruturado para melhor compreensão do LLM
    """
    try:
        import json
        from app.models import Epic
        
        epic = db.query(Epic).filter(Epic.id == epic_id).first()
        if not epic:
            logger.warning(f"Épico {epic_id} não encontrado")
            return contexto_extra or ""
        
        # 1. Buscar chunks otimizados
        optimal_chunks = get_optimal_chunks_for_features(epic_id, db)
        
        # 2. Buscar épicos irmãos para o firewall de escopo
        sibling_epic_titles = get_sibling_epics(epic_id, db)
        
        # 3. Construir estrutura JSON
        context_structure = {
            "Epic": {
                "Title": epic.title,
                "Description": epic.description,
                "Tags": epic.tags if epic.tags else []
            },
            "Chunks": optimal_chunks if optimal_chunks else [],
            "Instructions": contexto_extra if contexto_extra else "",
            "SiblingEpics": sibling_epic_titles  # Novo campo para o firewall
        }
        
        # 4. Converter para JSON string
        json_context = json.dumps(context_structure, ensure_ascii=False, indent=2)
        return json_context
        
    except Exception as e:
        logger.error(f"Erro ao construir contexto para features: {e}", exc_info=True)
        return contexto_extra or ""

def build_optimized_context_for_user_stories(feature_id: int, db: Session, contexto_extra: Optional[str] = None) -> str:
    """
    Constrói contexto hierárquico otimizado para geração de User Stories.
    Inclui o Épico-avô para contexto estratégico e a Feature-pai como escopo.
    """
    try:
        import json
        from app.models import Feature, Epic
        
        # 1. Buscar a Feature-pai
        feature = db.query(Feature).filter(Feature.id == feature_id).first()
        if not feature:
            logger.warning(f"Feature {feature_id} não encontrada para construção de contexto de User Story.")
            return contexto_extra or ""
            
        # 2. Buscar o Épico-avô
        epic = None
        if feature.parent:
            epic = db.query(Epic).filter(Epic.id == feature.parent).first()

        # 3. Construir a estrutura de contexto JSON
        context_structure = {
            "GrandparentEpic": {
                "Title": epic.title if epic else "N/A",
                "Description": epic.description if epic else "Contexto do épico não disponível."
            },
            "ParentFeature": {
                "Title": feature.title,
                "Description": feature.description
            },
            "Instructions": contexto_extra if contexto_extra else ""
        }
        
        # 4. Converter para JSON string
        json_context = json.dumps(context_structure, ensure_ascii=False, indent=2)
        return json_context

    except Exception as e:
        logger.error(f"Erro ao construir contexto para User Stories da feature {feature_id}: {e}", exc_info=True)
        return contexto_extra or ""

def build_optimized_context_for_tasks(user_story_id: int, db: Session, contexto_extra: Optional[str] = None) -> str:
    """
    Constrói contexto hierárquico otimizado para geração de Tasks.
    Inclui a Feature-avô para contexto estratégico e a User Story-pai como escopo.
    """
    try:
        import json
        from app.models import UserStory, Feature
        
        # 1. Buscar a User Story-pai
        user_story = db.query(UserStory).filter(UserStory.id == user_story_id).first()
        if not user_story:
            logger.warning(f"User Story {user_story_id} não encontrada para construção de contexto de Task.")
            return contexto_extra or ""
            
        # 2. Buscar a Feature-avô
        feature = None
        if user_story.parent:
            feature = db.query(Feature).filter(Feature.id == user_story.parent).first()

        # 3. Construir a estrutura de contexto JSON
        context_structure = {
            "GrandparentFeature": {
                "Title": feature.title if feature else "N/A",
                "Description": feature.description if feature else "Contexto da feature não disponível."
            },
            "ParentUserStory": {
                "Title": user_story.title,
                "Description": user_story.description,
                "Priority": user_story.priority if user_story.priority else "N/A",
                "AcceptanceCriteria": json.loads(user_story.acceptance_criteria) if user_story.acceptance_criteria else []
            },
            "Instructions": contexto_extra if contexto_extra else ""
        }
        
        # 4. Converter para JSON string
        json_context = json.dumps(context_structure, ensure_ascii=False, indent=2)
        return json_context

    except Exception as e:
        logger.error(f"Erro ao construir contexto para Tasks da user story {user_story_id}: {e}", exc_info=True)
        return contexto_extra or ""

def build_context_for_artifact_generation(
    parent_artifact_id: int,
    parent_type: str,
    task_type: str,
    db: Session,
    user_input: Optional[str] = None,
    contexto_extra: Optional[str] = None
) -> str:
    """
    Constrói contexto para geração de artefatos
    Prioriza contexto manual, fallback para construção automática
    """
    try:
        # Se for para gerar features a partir de um épico, construir o contexto otimizado
        if parent_type == "epic" and task_type == "feature":
            return build_optimized_context_for_features(parent_artifact_id, db, contexto_extra)
        
        # Se for para gerar user stories a partir de uma feature, construir o contexto hierárquico
        if parent_type == "feature" and task_type == "user_story":
            return build_optimized_context_for_user_stories(parent_artifact_id, db, contexto_extra)
        
        # Se for para gerar tasks a partir de uma user story, construir o contexto hierárquico
        if parent_type == "user_story" and task_type == "task":
            return build_optimized_context_for_tasks(parent_artifact_id, db, contexto_extra)

        # Lógica original para outros casos (se houver) e fallback
        if user_input:
            context = user_input
            if contexto_extra:
                context += f"\n\nINSTRUÇÕES ESPECIAIS: {contexto_extra}"
            return context
        
        # Fallback para outros tipos de artefatos que ainda não têm construção de contexto otimizada
        return contexto_extra or ""
        
    except Exception as e:
        logger.error(f"Erro ao construir contexto para artefato: {e}", exc_info=True)
        return contexto_extra or ""
