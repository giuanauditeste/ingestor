"""
Analisador Avançado de Qualidade para Features
==============================================

Este módulo utiliza múltiplas personas especializadas (Product Owner, Tech Lead, 
UX Designer, Business Analyst) para avaliar a qualidade das features geradas,
focando em cobertura de escopo, granularidade, relevância, fidelidade ao épico,
viabilidade técnica, experiência do usuário e alinhamento de negócio.

Utiliza o LLMAgent configurado no projeto para fazer as avaliações.
"""

import logging
import json
import re
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

from app.agents.llm_agent import LLMAgent

logger = logging.getLogger(__name__)

@dataclass
class QualityScores:
    """Estrutura para as pontuações de qualidade."""
    scope_coverage: float = 0.0
    chunk_coverage: float = 0.0
    granularity: float = 0.0
    epic_fidelity: float = 0.0
    clarity: float = 0.0
    technical_feasibility: float = 0.0
    business_alignment: float = 0.0

@dataclass
class QualityAnalysis:
    """Estrutura para as análises textuais de qualidade."""
    scope_coverage: str = "N/A"
    chunk_coverage: str = "N/A"
    granularity: str = "N/A"
    epic_fidelity: str = "N/A"
    clarity: str = "N/A"
    technical_feasibility: str = "N/A"
    business_alignment: str = "N/A"

@dataclass
class RedFlags:
    """Estrutura para os pontos de atenção críticos."""
    missing_from_epic: List[str] = field(default_factory=list)
    missing_from_chunks: List[str] = field(default_factory=list)
    redundant_features: List[str] = field(default_factory=list)
    scope_creep_issues: List[str] = field(default_factory=list)

@dataclass
class Recommendations:
    """Estrutura para as recomendações de melhoria."""
    immediate_improvements: List[str] = field(default_factory=list)
    prompt_optimizations: List[str] = field(default_factory=list)

@dataclass
class AdvancedFeatureQualityReport:
    """Estrutura do relatório avançado e crítico de qualidade das features."""
    scores: QualityScores = field(default_factory=QualityScores)
    analysis: QualityAnalysis = field(default_factory=QualityAnalysis)
    red_flags: RedFlags = field(default_factory=RedFlags)
    recommendations: Recommendations = field(default_factory=Recommendations)
    overall_score: float = 0.0

class AdvancedFeatureQualityAnalyzer:
    """Analisador avançado de qualidade para features com persona crítica."""

    def __init__(self):
        self.llm_agent = LLMAgent()
        self.system_prompt = (
            "Você é um Principal Quality Engineer da Amazon, conhecido por sua "
            "atenção obsessiva aos detalhes e por sua intolerância a ambiguidades, "
            "falhas de escopo e documentação incompleta. Sua missão é garantir "
            "que cada artefato atinja o padrão 'Amazon Bar' de excelência. "
            "Você é cético por natureza e sua principal função é encontrar falhas "
            "antes que elas se tornem problemas. Seja implacável, mas justo. "
            "Suas respostas devem ser exclusivamente no formato JSON solicitado, "
            "sem exceções."
        )

    def _convert_features_to_string(self, features: List[Dict[str, Any]]) -> str:
        """Converte uma lista de features para uma string formatada."""
        feature_list_str = []
        for i, feature in enumerate(features, 1):
            title = feature.get('title', 'N/A')
            description = feature.get('description', 'N/A')
            
            feature_str = f"""
    - Feature {i}: '{title}'
      Descrição: {description}
            """
            feature_list_str.append(feature_str)
        return "\n".join(feature_list_str)

    def _build_user_prompt(self, epic_title: str, epic_description: str, 
                           chunks_context: str, features_str: str) -> str:
        """Constrói o prompt consolidado para o usuário."""
        return f"""
**TAREFA DE AUDITORIA DE QUALIDADE**

**ÉPICO DE REFERÊNCIA:**
- **Título:** "{epic_title}"
- **Descrição:** "{epic_description}"

**CHUNKS DE CONTEXTO (Fonte da Verdade):**
{chunks_context}

**FEATURES SOB ANÁLISE:**
{features_str}

**INSTRUÇÕES DE AVALIAÇÃO (Seja implacável):**
Avalie o conjunto de features em relação ao épico e aos chunks de contexto, fornecendo uma pontuação de 1 (inaceitável) a 5 (excepcional) e uma análise detalhada para CADA um dos seguintes critérios:

1.  **COBERTURA DO ESCOPO:** As features cobrem TODAS as funcionalidades e requisitos descritos no ÉPICO? Há lacunas óbvias?
2.  **COBERTURA DOS CHUNKS:** As features extraem TODO o valor e informações relevantes contidos nos CHUNKS? Algo importante dos chunks foi deixado de fora?
3.  **ATOMICIDADE E GRANULARIDADE:** Cada feature representa UMA ÚNICA unidade de valor, coesa e testável? Ou são épicos disfarçados ou tarefas muito pequenas?
4.  **FIDELIDADE AO ESCOPO (ZERO SCOPE CREEP):** As features se mantêm estritamente dentro dos limites do ÉPICO? Alguma feature introduz conceitos ou funcionalidades que pertencem a outros escopos?
5.  **CLAREZA E PRECISÃO:** Títulos e descrições são inequívocos? Um desenvolvedor conseguiria implementar a feature sem precisar fazer perguntas de esclarecimento?
6.  **VIABILIDADE TÉCNICA (Análise Cética):** As descrições implicam em complexidades técnicas irrealistas, dependências mágicas ou ignoram restrições óbvias?
7.  **ALINHAMENTO DE NEGÓCIO:** As features geram valor claro para o negócio ou para o usuário final, conforme descrito no épico?

**IDENTIFICAÇÃO DE "RED FLAGS" (OBRIGATÓRIO):**
Liste problemas específicos e acionáveis. Seja direto.
- **Funcionalidades Faltantes (do Épico):** Quais funcionalidades explícitas do épico NÃO foram cobertas por nenhuma feature?
- **Funcionalidades Perdidas (dos Chunks):** Quais informações ou requisitos importantes dos CHUNKS foram ignorados?
- **Features Redundantes ou Sobrepostas:** Quais features têm escopos que se sobrepõem significativamente?
- **Problemas de Scope Creep:** Quais features extrapolam o escopo definido pelo épico?

**RECOMENDAÇÕES ESTRATÉGICAS:**
Forneça sugestões claras para melhorar a qualidade geral.
- **Melhorias Imediatas:** O que precisa ser corrigido AGORA no conjunto de features atual?
- **Otimização de Prompts:** Como o prompt de geração de features poderia ser melhorado para evitar os erros que você encontrou?

**FORMATO DE SAÍDA (JSON ESTRITO):**
Responda APENAS com o objeto JSON abaixo.
{{
  "scores": {{
    "scope_coverage": <score_1_a_5>,
    "chunk_coverage": <score_1_a_5>,
    "granularity": <score_1_a_5>,
    "epic_fidelity": <score_1_a_5>,
    "clarity": <score_1_a_5>,
    "technical_feasibility": <score_1_a_5>,
    "business_alignment": <score_1_a_5>
  }},
  "analysis": {{
    "scope_coverage": "<sua análise detalhada>",
    "chunk_coverage": "<sua análise detalhada>",
    "granularity": "<sua análise detalhada>",
    "epic_fidelity": "<sua análise detalhada>",
    "clarity": "<sua análise detalhada>",
    "technical_feasibility": "<sua análise detalhada>",
    "business_alignment": "<sua análise detalhada>"
  }},
  "red_flags": {{
    "missing_from_epic": ["<funcionalidade faltante 1>", "..."],
    "missing_from_chunks": ["<informação perdida 1>", "..."],
    "redundant_features": ["<título da feature redundante 1>", "..."],
    "scope_creep_issues": ["<título da feature com scope creep 1>", "..."]
  }},
  "recommendations": {{
    "immediate_improvements": ["<melhoria acionável 1>", "..."],
    "prompt_optimizations": ["<sugestão para o prompt de geração 1>", "..."]
  }}
}}
"""

    def _analyze_with_persona(self, persona_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
        """Executa análise com uma persona específica."""
        try:
            prompt_data = {
                "system": persona_prompt,
                "user": user_prompt
            }
            
            logger.info("Analisando com a persona de Principal Quality Engineer...")
            response = self.llm_agent.generate_text(prompt_data)
            response_text = response.get("text", "")
            
            if not response_text:
                logger.error("Resposta vazia do LLM")
                return None
                
            result = self._extract_json_from_response(response_text)
            if not result:
                logger.error("Falha ao extrair JSON da resposta")
                return None
                
            return result
        except Exception as e:
            logger.error(f"Erro na análise com persona: {e}", exc_info=True)
            return None

    def _extract_json_from_response(self, response_text: str) -> Optional[Dict[str, Any]]:
        """Extrai o objeto JSON da resposta do LLM, limpando-o se necessário."""
        try:
            # Tentar encontrar JSON em bloco de código
            match = re.search(r"```json\s*({.*?})\s*```", response_text, re.DOTALL | re.IGNORECASE)
            if match:
                json_str = match.group(1)
            else:
                # Tentar encontrar JSON simples
                start_index = response_text.find('{')
                end_index = response_text.rfind('}') + 1
                if start_index != -1 and end_index != -1:
                    json_str = response_text[start_index:end_index]
                else:
                    logger.error("Nenhum JSON encontrado na resposta da análise.")
                    logger.debug(f"Resposta completa: {response_text[:500]}...")
                    return None
            
            # Limpar e validar JSON
            json_str = json_str.strip()
            if not json_str:
                logger.error("JSON vazio encontrado")
                return None
                
            result = json.loads(json_str)
            
            # Validar se é um dicionário
            if not isinstance(result, dict):
                logger.error("Resposta não é um dicionário JSON válido")
                return None
                
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Falha ao decodificar JSON da resposta da análise: {e}")
            logger.debug(f"JSON problemático: {json_str[:200]}...")
            return None
        except Exception as e:
            logger.error(f"Erro inesperado ao processar JSON: {e}")
            return None

    def analyze(self, epic_data: Dict[str, Any], generated_features: List[Dict[str, Any]], 
                context_chunks: List[str] = None) -> Optional[AdvancedFeatureQualityReport]:
        """Avalia a qualidade de um conjunto de features geradas usando múltiplas personas."""
        if not generated_features:
            logger.warning("Nenhuma feature foi fornecida para análise.")
            return None

        features_str = self._convert_features_to_string(generated_features)
        epic_title = epic_data.get('title', 'N/A')
        epic_description = epic_data.get('description', 'N/A')

        chunks_context = "Nenhum chunk de contexto fornecido."
        if context_chunks:
            chunks_preview = "\n".join([f"- {chunk[:500]}..." for chunk in context_chunks])
            chunks_context = f"--- CONTEXTO DOS CHUNKS UTILIZADOS ---\n{chunks_preview}\n"

        user_prompt = self._build_user_prompt(
            epic_title, epic_description, chunks_context, features_str
        )
        
        analysis_result = self._analyze_with_persona(self.system_prompt, user_prompt)

        if not analysis_result:
            logger.error("Falha na análise crítica. A resposta do LLM foi inválida.")
            return None
            
        return self._consolidate_results(analysis_result)

    def _consolidate_results(self, analysis_data: Dict[str, Any]) -> Optional[AdvancedFeatureQualityReport]:
        """Consolida os resultados da análise em um objeto de relatório."""
        try:
            scores_data = analysis_data.get("scores", {})
            scores = QualityScores(**scores_data)
            
            analysis_text_data = analysis_data.get("analysis", {})
            analysis_texts = QualityAnalysis(**analysis_text_data)
            
            red_flags_data = analysis_data.get("red_flags", {})
            red_flags = RedFlags(**red_flags_data)
            
            recommendations_data = analysis_data.get("recommendations", {})
            recommendations = Recommendations(**recommendations_data)
            
            # Calcular score geral
            score_values = [getattr(scores, k) for k in scores.__dataclass_fields__]
            valid_scores = [s for s in score_values if isinstance(s, (int, float))]
            overall_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
            
            return AdvancedFeatureQualityReport(
                scores=scores,
                analysis=analysis_texts,
                red_flags=red_flags,
                recommendations=recommendations,
                overall_score=overall_score
            )
        except (TypeError, KeyError) as e:
            logger.error(f"Erro ao consolidar resultados da análise: {e}")
            logger.debug(f"Dados problemáticos: {analysis_data}")
            return None
