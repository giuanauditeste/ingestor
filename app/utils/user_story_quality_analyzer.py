"""
Analisador Avançado de Qualidade para User Stories
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

from app.agents.llm_agent import LLMAgent
from app.utils.epic_quality_analyzer import extract_json_from_response

logger = logging.getLogger(__name__)

@dataclass
class UserStoryQualityReport:
    """Relatório de qualidade para uma User Story."""
    scores: Dict[str, float] = field(default_factory=dict)
    analysis: Dict[str, str] = field(default_factory=dict)
    red_flags: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    overall_score: float = 0.0

class UserStoryQualityAnalyzer:
    """Analisador avançado de qualidade para User Stories."""

    def __init__(self):
        self.llm_agent = LLMAgent()
        self.system_prompt = (
            "Você é um Agile Coach e Principal Product Owner, especialista em "
            "refinar backlogs e garantir que cada User Story atenda aos mais altos "
            "padrões de qualidade. Sua missão é avaliar a User Story fornecida "
            "com base nos critérios INVEST e na sua aderência ao contexto estratégico."
        )

    def analyze_user_story_quality(self, epic_context: Dict[str, Any], feature_context: Dict[str, Any], user_story: Dict[str, Any]) -> Optional[UserStoryQualityReport]:
        """Avalia a qualidade de uma única User Story."""
        
        user_prompt = self._build_prompt(epic_context, feature_context, user_story)
        analysis_result = self._analyze_with_llm(user_prompt)
        return self._consolidate_report(analysis_result)

    def _build_prompt(self, epic: Dict[str, Any], feature: Dict[str, Any], story: Dict[str, Any]) -> str:
        return f"""
**TAREFA DE AUDITORIA DE QUALIDADE (USER STORY)**

**CONTEXTO ESTRATÉGICO (ÉPICO):**
- Título: {epic.get('title', 'N/A')}
- Descrição: {epic.get('description', 'N/A')}

**ESCOPO DA FUNCIONALIDADE (FEATURE):**
- Título: {feature.get('title', 'N/A')}
- Descrição: {feature.get('description', 'N/A')}

---
**USER STORY PARA AVALIAÇÃO:**
```json
{story}
```
---

**INSTRUÇÕES DE AVALIAÇÃO (Seja rigoroso e construtivo):**
Avalie a User Story acima nos seguintes critérios, fornecendo uma pontuação de 1.0 a 5.0 para cada.

1.  **ALINHAMENTO E VALOR (Value):** A story contribui claramente para o objetivo da Feature? O valor para o usuário (o "para que...") está bem definido e alinhado com a estratégia do Épico?
2.  **ESCOPO E TAMANHO (Small):** O escopo da story é pequeno e bem definido o suficiente para ser concluído em uma fração de sprint? Ou ela é, na verdade, uma mini-feature disfarçada?
3.  **TESTABILIDADE E CRITÉRIOS (Testable):** Os Critérios de Aceitação (ACs) são claros, específicos e testáveis? Eles cobrem os cenários principais, incluindo exceções? O DoR e o DoD são realistas e apropriados?
4.  **CLAREZA E INDEPENDÊNCIA (Independent & Negotiable):** A story está escrita de forma clara e inequívoca? Ela pode ser desenvolvida sem depender estritamente de outra story?

**IDENTIFICAÇÃO DE "RED FLAGS":**
Liste quaisquer problemas graves que você identificar, como:
- "Escopo Mal Definido": A story é muito grande ou vaga.
- "Valor de Negócio Incerto": O benefício para o usuário não está claro.
- "Critérios de Aceitação Fracos": Os ACs são ambíguos ou não testáveis.
- "Dependência Excessiva": A story não pode ser desenvolvida de forma independente.
- " desalinhamento Estratégico": A story não parece pertencer à Feature ou ao Épico.

**FORMATO DE SAÍDA (JSON ESTRITO):**
Responda APENAS com o objeto JSON.
{{
  "scores": {{ "alignment_value": <score>, "scope_size": <score>, "testability_criteria": <score>, "clarity_independence": <score> }},
  "analysis": {{ "alignment_value": "<análise>", "scope_size": "<análise>", "testability_criteria": "<análise>", "clarity_independence": "<análise>" }},
  "red_flags": ["<lista de problemas>"],
  "recommendations": ["<lista de melhorias>"]
}}
"""

    def _analyze_with_llm(self, user_prompt: str) -> Optional[Dict[str, Any]]:
        """Chama o LLM e parseia a resposta."""
        try:
            prompt_data = {"system": self.system_prompt, "user": user_prompt}
            response = self.llm_agent.generate_text(prompt_data)
            response_text = response.get("text", "")
            if not response_text:
                logger.error("Resposta do LLM para análise de qualidade da User Story está vazia.")
                return None
            return extract_json_from_response(response_text)
        except Exception as e:
            logger.error(f"Erro na chamada do LLM para análise de qualidade da User Story: {e}", exc_info=True)
            return None

    def _consolidate_report(self, analysis_data: Dict[str, Any]) -> Optional[UserStoryQualityReport]:
        """Consolida os dados em um objeto de relatório."""
        if not analysis_data:
            return None
        try:
            scores = analysis_data.get("scores", {})
            score_values = [v for v in scores.values() if isinstance(v, (int, float))]
            overall_score = sum(score_values) / len(score_values) if score_values else 0.0

            return UserStoryQualityReport(
                scores=scores,
                analysis=analysis_data.get("analysis", {}),
                red_flags=analysis_data.get("red_flags", []),
                recommendations=analysis_data.get("recommendations", []),
                overall_score=overall_score
            )
        except (TypeError, KeyError) as e:
            logger.error(f"Erro ao consolidar relatório de qualidade da User Story: {e}")
            return None
