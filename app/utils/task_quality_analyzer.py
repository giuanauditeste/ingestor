"""
Analisador Avançado de Qualidade para Tasks
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

from app.agents.llm_agent import LLMAgent
from app.utils.epic_quality_analyzer import extract_json_from_response

logger = logging.getLogger(__name__)

@dataclass
class TaskQualityReport:
    """Relatório de qualidade para uma Task."""
    scores: Dict[str, float] = field(default_factory=dict)
    analysis: Dict[str, str] = field(default_factory=dict)
    red_flags: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    overall_score: float = 0.0

class TaskQualityAnalyzer:
    """Analisador avançado de qualidade para Tasks."""

    def __init__(self):
        self.llm_agent = LLMAgent()
        self.system_prompt = (
            "Você é um Tech Lead Principal e especialista em Scrum, "
            "especialista em refinar backlogs técnicos e garantir que cada Task "
            "atenda aos mais altos padrões de qualidade técnica. Sua missão é "
            "avaliar a Task fornecida com base nos critérios de atomicidade técnica, "
            "clareza de implementação e realismo de estimativas."
        )

    def analyze_task_quality(self, feature_context: Dict[str, Any], user_story_context: Dict[str, Any], task: Dict[str, Any]) -> Optional[TaskQualityReport]:
        """Avalia a qualidade de uma única Task."""
        
        user_prompt = self._build_prompt(feature_context, user_story_context, task)
        analysis_result = self._analyze_with_llm(user_prompt)
        return self._consolidate_report(analysis_result)

    def _build_prompt(self, feature: Dict[str, Any], user_story: Dict[str, Any], task: Dict[str, Any]) -> str:
        return f"""
**TAREFA DE AUDITORIA DE QUALIDADE (TASK)**

**CONTEXTO ESTRATÉGICO (FEATURE):**
- Título: {feature.get('title', 'N/A')}
- Descrição: {feature.get('description', 'N/A')}

**ESCOPO DA USER STORY:**
- Título: {user_story.get('title', 'N/A')}
- Descrição: {user_story.get('description', 'N/A')}
- Prioridade: {user_story.get('priority', 'N/A')}
- Critérios de Aceitação: {user_story.get('acceptance_criteria', [])}

---
**TASK PARA AVALIAÇÃO:**
```json
{task}
```
---

**INSTRUÇÕES DE AVALIAÇÃO (Seja rigoroso e construtivo):**
Avalie a Task acima nos seguintes critérios, fornecendo uma pontuação de 1.0 a 5.0 para cada.

1. **CLAREZA E ACIONABILIDADE (Peso 2x):** A task é clara o suficiente para um profissional começar a trabalhar imediatamente? A descrição especifica o que fazer, como fazer e quando está completa?
2. **ATOMICIDADE TÉCNICA:** A task é pequena e focada em uma única responsabilidade técnica? Pode ser concluída em 1-2 dias sem dependências externas?
3. **ALINHAMENTO COM USER STORY:** A task contribui diretamente para a conclusão da User Story? Está alinhada com os critérios de aceitação?
4. **ESTIMATIVA E DIREÇÃO PROFISSIONAL:** A estimativa em horas é realista? O perfil profissional atribuído é adequado para a complexidade da task?

**IDENTIFICAÇÃO DE "RED FLAGS":**
Liste quaisquer problemas graves que você identificar, como:
- "Descrição Vaga": A task não especifica claramente o que fazer (sem invenção de tecnologias não contextualizadas).
- "Escopo Muito Amplo": A task é muito grande ou complexa para ser concluída em 1-2 dias.
- "Desalinhamento Técnico": A task não contribui diretamente para a User Story.
- "Estimativa Irrealista": A estimativa está muito alta ou muito baixa para a complexidade real.
- "Perfil Inadequado": O profissional atribuído não é adequado para a task.
- "Invenção de Tecnologias": A task sugere tecnologias específicas que não estão no contexto fornecido.

**FORMATO DE SAÍDA (JSON ESTRITO):**
Responda APENAS com o objeto JSON.
{{
  "scores": {{ "clarity_actionability": <score>, "technical_atomicity": <score>, "user_story_alignment": <score>, "estimate_professional_direction": <score> }},
  "analysis": {{ "clarity_actionability": "<análise>", "technical_atomicity": "<análise>", "user_story_alignment": "<análise>", "estimate_professional_direction": "<análise>" }},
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
                logger.error("Resposta do LLM para análise de qualidade da Task está vazia.")
                return None
            return extract_json_from_response(response_text)
        except Exception as e:
            logger.error(f"Erro na chamada do LLM para análise de qualidade da Task: {e}", exc_info=True)
            return None

    def _consolidate_report(self, analysis_data: Dict[str, Any]) -> Optional[TaskQualityReport]:
        """Consolida os dados em um objeto de relatório."""
        if not analysis_data:
            return None
        try:
            scores = analysis_data.get("scores", {})
            score_values = [v for v in scores.values() if isinstance(v, (int, float))]
            overall_score = sum(score_values) / len(score_values) if score_values else 0.0

            return TaskQualityReport(
                scores=scores,
                analysis=analysis_data.get("analysis", {}),
                red_flags=analysis_data.get("red_flags", []),
                recommendations=analysis_data.get("recommendations", []),
                overall_score=overall_score
            )
        except (TypeError, KeyError) as e:
            logger.error(f"Erro ao consolidar relatório de qualidade da Task: {e}")
            return None
