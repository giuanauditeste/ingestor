"""
Analisador Avançado de Qualidade para Épicos
===========================================

Este módulo utiliza a persona crítica de "Principal Quality Engineer" para
avaliar a qualidade dos épicos em duas fases distintas:
1.  **Detecção:** Avalia a qualidade dos épicos brutos gerados.
2.  **Enriquecimento:** Avalia o valor agregado e a consistência do épico enriquecido.
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
import re
import json

from app.agents.llm_agent import LLMAgent

logger = logging.getLogger(__name__)


# --- Funções Auxiliares de Extração de JSON ---

def extract_json_from_response(response_text: str) -> Optional[Dict[str, Any]]:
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
        
        json_str = json_str.strip()
        if not json_str:
            logger.error("JSON vazio encontrado")
            return None
            
        result = json.loads(json_str)
        
        if not isinstance(result, dict):
            logger.error("Resposta não é um dicionário JSON válido")
            return None
            
        return result
        
    except json.JSONDecodeError as e:
        logger.error(f"Falha ao decodificar JSON da resposta da análise: {e}")
        return None
    except Exception as e:
        logger.error(f"Erro inesperado ao processar JSON: {e}")
        return None

# --- Estruturas de Relatório (Dataclasses) ---

@dataclass
class DetectionQualityReport:
    """Relatório de qualidade para a fase de Detecção."""
    scores: Dict[str, float] = field(default_factory=dict)
    analysis: Dict[str, str] = field(default_factory=dict)
    red_flags: Dict[str, List[str]] = field(default_factory=dict)
    recommendations: Dict[str, List[str]] = field(default_factory=dict)
    overall_score: float = 0.0

@dataclass
class EnrichmentQualityReport:
    """Relatório de qualidade para a fase de Enriquecimento."""
    scores: Dict[str, float] = field(default_factory=dict)
    analysis: Dict[str, str] = field(default_factory=dict)
    red_flags: Dict[str, List[str]] = field(default_factory=dict)
    recommendations: Dict[str, List[str]] = field(default_factory=dict)
    overall_score: float = 0.0


class AdvancedEpicQualityAnalyzer:
    """Analisador avançado de qualidade para Épicos."""

    def __init__(self):
        self.llm_agent = LLMAgent()
        self.system_prompt = (
            "Você é um Principal Quality Engineer da Amazon, conhecido por sua "
            "atenção obsessiva aos detalhes e por sua capacidade de reconhecer "
            "melhorias reais em artefatos de produto. Sua missão é garantir "
            "que cada artefato atinja o padrão 'Amazon Bar' de excelência, "
            "mas também RECONHECER quando melhorias significativas foram implementadas. "
            "Você é cético por natureza, mas justo e objetivo. Sua função é "
            "encontrar falhas reais, não penalizar por expectativas irreais. "
            "Seja rigoroso, mas reconheça o progresso genuíno. "
            "Suas respostas devem ser exclusivamente no formato JSON solicitado, "
            "sem exceções."
        )

    def analyze_detection_quality(self, document_context: str, detected_epics: List[Dict[str, Any]]) -> Optional[DetectionQualityReport]:
        """Avalia a qualidade da fase de detecção de épicos."""
        
        epics_str = self._convert_epics_to_string(detected_epics)
        user_prompt = self._build_detection_prompt(document_context, epics_str)
        
        analysis_result = self._analyze_with_llm(user_prompt)
        return self._consolidate_report(DetectionQualityReport, analysis_result)

    def analyze_enrichment_quality(self, original_epic: Dict[str, Any], enriched_epic: Dict[str, Any], chunks_context: str) -> Optional[EnrichmentQualityReport]:
        """Avalia a qualidade da fase de enriquecimento de um épico."""
        
        user_prompt = self._build_enrichment_prompt(original_epic, enriched_epic, chunks_context)
        
        analysis_result = self._analyze_with_llm(user_prompt)
        return self._consolidate_report(EnrichmentQualityReport, analysis_result)

    def _build_detection_prompt(self, document_context: str, epics_str: str) -> str:
        """Constrói o prompt para a análise de DETECÇÃO."""
        return f"""
**TAREFA DE AUDITORIA DE QUALIDADE (FASE DE DETECÇÃO)**

**DOCUMENTO ORIGINAL (Fonte da Verdade):**
```
{document_context[:8000]}...
```

**ÉPICOS DETECTADOS (Para sua avaliação):**
```
{epics_str}
```

**INSTRUÇÕES DE AVALIAÇÃO (Seja implacável):**
**PONTUAÇÃO OBRIGATÓRIA:** As pontuações DEVEM estar estritamente no intervalo de 1.0 a 5.0. NÃO forneça notas fora deste intervalo sob nenhuma circunstância.

Avalie o conjunto de épicos detectados em relação ao documento original, fornecendo uma pontuação de 1 (inaceitável) a 5 (excepcional) e uma análise detalhada para CADA um dos seguintes critérios:

1.  **ACURÁCIA DA IDENTIFICAÇÃO:** Os títulos dos épicos detectados representam corretamente os pilares estratégicos principais do documento? Avalie se os títulos capturam os temas centrais sem perder informações importantes.
2.  **ACURÁCIA DA ASSOCIAÇÃO:** Os chunks associados a cada épico são realmente relevantes para aquele tema? Avalie se as associações fazem sentido lógico baseado no conteúdo do documento.
3.  **ATOMICIDADE:** Cada épico foca em UMA ÚNICA e coesa iniciativa de negócio ou jornada de usuário? Ou eles misturam responsabilidades que deveriam ser divididas?
4.  **REDUNDÂNCIA:** Quão distintos são os épicos entre si? Uma nota alta (5) significa que não há sobreposição. Uma nota baixa (1) significa que há épicos duplicados.
5.  **RELEVÂNCIA ESTRATÉGICA:** Cada épico representa um objetivo de alto nível? Ou alguns são muito detalhados e se parecem mais com features?

**IDENTIFICAÇÃO DE "RED FLAGS" (OBRIGATÓRIO):**
- **Pilares Ignorados:** Quais temas importantes do documento não foram cobertos por nenhum título de épico?
- **Associações Incorretas:** Quais épicos têm chunks associados que não fazem sentido para aquele tema?
- **Épicos Sobrepostos:** Quais épicos têm escopos redundantes ou muito similares?
- **Épicos 'Grandes Demais':** Quais épicos misturam múltiplos conceitos e deveriam ser divididos?
- **Épicos 'Pequenos Demais':** Quais épicos são tão específicos que deveriam ser features?

**FORMATO DE SAÍDA (JSON ESTRITO):**
Responda APENAS com o objeto JSON abaixo.
{{
  "scores": {{ "identification_accuracy": <score>, "association_accuracy": <score>, "atomicity": <score>, "redundancy": <score>, "strategic_relevance": <score> }},
  "analysis": {{ "identification_accuracy": "<análise>", "association_accuracy": "<análise>", "atomicity": "<análise>", "redundancy": "<análise>", "strategic_relevance": "<análise>" }},
  "red_flags": {{ "missed_pillars": [], "incorrect_associations": [], "overlapping_epics": [], "oversized_epics": [], "undersized_epics": [] }},
  "recommendations": {{ "immediate_improvements": [], "prompt_optimizations": [] }}
}}
"""

    def _build_enrichment_prompt(self, original_epic: Dict[str, Any], enriched_epic: Dict[str, Any], chunks_context: str) -> str:
        """Constrói o prompt para a análise de ENRIQUECIMENTO."""
        
        original_epic_str = f"Título: {original_epic.get('title', 'N/A')}\\nDescrição: {original_epic.get('description', 'N/A')}"
        enriched_epic_str = f"Título: {enriched_epic.get('title', 'N/A')}\\nDescrição: {enriched_epic.get('description', 'N/A')}"

        return f"""
**TAREFA DE AUDITORIA DE QUALIDADE (FASE DE ENRIQUECIMENTO)**

**ÉPICO ORIGINAL (Ponto de Partida):**
```
{original_epic_str}
```

**CHUNKS DE CONTEXTO (Fonte da Verdade para Detalhes):**
```
{chunks_context[:8000]}...
```

**ÉPICO ENRIQUECIDO (Resultado a ser avaliado):**
```
{enriched_epic_str}
```

**INSTRUÇÕES DE AVALIAÇÃO (Seja um Arquiteto de Produto Estratégico, não um mero validador):**
**PONTUAÇÃO OBRIGATÓRIA:** As pontuações DEVEM estar estritamente no intervalo de 1.0 a 5.0.

Sua missão é avaliar se o enriquecimento transformou o épico original em um artefato estratégico, completo e acionável. **RECONHEÇA as melhorias reais** que o prompt V13 está gerando.

1.  **VALOR AGREGADO E SÍNTESE (Peso 2x):** 
    - **RECONHEÇA:** Se a descrição conectou informações de diferentes chunks de forma inteligente
    - **RECONHEÇA:** Se houve síntese estratégica que vai além de simples listagem
    - **RECONHEÇA:** Se o épico agora tem uma visão mais coesa e estratégica
    - **NÃO PENALIZE:** Por não conectar com "objetivos de negócios do AISYS" se isso não estiver nos chunks

2.  **PROFUNDIDADE E ESPECIFICIDADE:** 
    - **RECONHEÇA:** Se a descrição incluiu detalhes técnicos específicos dos chunks
    - **RECONHEÇA:** Se há funcionalidades, métricas ou requisitos mais detalhados
    - **RECONHEÇA:** Se o épico agora é mais acionável para equipes de desenvolvimento
    - **NÃO PENALIZE:** Por não explicar "como implementar" se isso não estiver nos chunks

3.  **FIDELIDADE E COMPLETUDE DO CONTEXTO:** 
    - **RECONHEÇA:** Se informações relevantes dos chunks foram incorporadas
    - **RECONHEÇA:** Se o épico respeitou o escopo definido pelos "OUTROS ÉPICOS"
    - **RECONHEÇA:** Se houve uso inteligente das informações disponíveis
    - **NÃO PENALIZE:** Por não "esgotar completamente" se o contexto for limitado

4.  **CLAREZA E ESTRUTURA ACIONÁVEL:** 
    - **RECONHEÇA:** Se a estrutura está clara e organizada
    - **RECONHEÇA:** Se o título foi aprimorado para refletir melhor o conteúdo
    - **RECONHEÇA:** Se há seções bem definidas (Objetivos, Funcionalidades, Métricas, etc.)
    - **NÃO PENALIZE:** Por não ter "subtítulos mais descritivos" se a estrutura estiver adequada

**IDENTIFICAÇÃO DE "RED FLAGS" (SEJA JUSTO):**
- **Síntese Fraca:** Apenas se o épico realmente não conectou informações ou gerou valor
- **Informações Cruciais Ignoradas:** Apenas se informações claramente relevantes e disponíveis foram ignoradas
- **Ambiguidade Persistente:** Apenas se há seções realmente vagas que impedem a ação
- **Scope Creep Real:** Apenas se há invasão clara do escopo de outros épicos

**FORMATO DE SAÍDA (JSON ESTRITO):**
Responda APENAS com o objeto JSON abaixo.
{{
  "scores": {{ "value_add_synthesis": <score>, "depth_specificity": <score>, "context_fidelity_completeness": <score>, "clarity_structure": <score> }},
  "analysis": {{ "value_add_synthesis": "<análise>", "depth_specificity": "<análise>", "context_fidelity_completeness": "<análise>", "clarity_structure": "<análise>" }},
  "red_flags": {{ "weak_synthesis": [], "missed_critical_info": [], "persistent_ambiguity": [], "real_scope_creep": [] }},
  "recommendations": {{ "synthesis_improvements": [], "depth_improvements": [], "missed_info_points": [] }}
}}
"""

    def _convert_epics_to_string(self, epics: List[Dict[str, Any]]) -> str:
        """Converte uma lista de épicos para uma string formatada."""
        epic_list_str = []
        for i, epic in enumerate(epics, 1):
            title = epic.get('title', 'N/A')
            description = epic.get('description', 'N/A')
            epic_list_str.append(f"  - Épico {i}: '{title}'\\n    Descrição: {description}")
        return "\\n".join(epic_list_str)

    def _analyze_with_llm(self, user_prompt: str) -> Optional[Dict[str, Any]]:
        """Função auxiliar para chamar o LLM e parsear a resposta."""
        try:
            prompt_data = {"system": self.system_prompt, "user": user_prompt}
            logger.info("Analisando qualidade do épico com a persona de Principal Quality Engineer...")
            
            response = self.llm_agent.generate_text(prompt_data)
            response_text = response.get("text", "")
            
            if not response_text:
                logger.error("Resposta do LLM para análise de qualidade do épico está vazia.")
                return None
            
            return extract_json_from_response(response_text)
        except Exception as e:
            logger.error(f"Erro na chamada do LLM para análise de qualidade do épico: {e}", exc_info=True)
            return None

    def _consolidate_report(self, report_class, analysis_data: Dict[str, Any]) -> Any:
        """Consolida os dados da análise em um objeto de relatório."""
        if not analysis_data:
            return None
            
        try:
            scores = analysis_data.get("scores", {})
            score_values = [v for v in scores.values() if isinstance(v, (int, float))]
            overall_score = sum(score_values) / len(score_values) if score_values else 0.0

            return report_class(
                scores=scores,
                analysis=analysis_data.get("analysis", {}),
                red_flags=analysis_data.get("red_flags", {}),
                recommendations=analysis_data.get("recommendations", {}),
                overall_score=overall_score
            )
        except (TypeError, KeyError) as e:
            logger.error(f"Erro ao consolidar relatório de qualidade do épico: {e}")
            return None
