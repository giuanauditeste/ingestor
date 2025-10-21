"""
Módulo de Análise de Qualidade para a Fase de Detecção de Épicos
===================================================================

Este módulo utiliza um LLM como "juiz" para avaliar a qualidade
dos épicos brutos gerados na fase de detecção, focando em cobertura,
relevância, atomicidade e sobreposição.

Autor: AISYS Team
Data: 2024
"""

import logging
import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import re # Added missing import for regex

from app.agents.llm_agent import LLMAgent

logger = logging.getLogger(__name__)

@dataclass
class DetectionQualityReport:
    """Estrutura do relatório de qualidade da fase de detecção."""
    topic_coverage_score: float  # Nota de 1-5
    relevance_score: float       # Nota de 1-5
    atomicity_score: float       # Nota de 1-5
    redundancy_score: float      # Nota de 1-5 (Nota alta = baixa redundância)
    overall_score: float         # Média das notas
    
    coverage_analysis: str       # Justificativa para a nota de cobertura
    relevance_analysis: str      # Justificativa para a nota de relevância
    atomicity_analysis: str      # Justificativa para a nota de atomicidade
    redundancy_analysis: str     # Justificativa para a nota de redundância
    
    project_manager_feedback: str # Análise geral da persona de GP
    suggestions_for_improvement: List[str] # Sugestões acionáveis

class DetectionQualityAnalyzer:
    """Analisador de qualidade para a fase de detecção de épicos."""

    def __init__(self):
        self.llm_agent = LLMAgent()

    def _convert_epics_to_string(self, epics: List[Dict[str, Any]]) -> str:
        """Converte uma lista de épicos para uma string formatada."""
        epic_list_str = []
        for i, epic in enumerate(epics, 1):
            title = epic.get('title', 'N/A')
            description = epic.get('description', 'N/A')
            tags = ", ".join(epic.get('tags', []))
            epic_list_str.append(f"  - Épico {i}: '{title}'\n    Descrição: {description}\n    Tags: [{tags}]")
        return "\n".join(epic_list_str)

    def analyze(self, original_document: str, detected_epics: List[Dict[str, Any]]) -> Optional[DetectionQualityReport]:
        """
        Avalia a qualidade de um conjunto de épicos detectados.

        Args:
            original_document: O texto completo original usado como fonte.
            detected_epics: A lista de épicos brutos gerados na fase de detecção.

        Returns:
            Um `DetectionQualityReport` com a análise completa, ou `None` em caso de erro.
        """
        if not detected_epics:
            logger.warning("Nenhum épico detectado foi fornecido para análise.")
            return None

        epics_str = self._convert_epics_to_string(detected_epics)

        prompt = f"""
        **PERSONA:** Você é um Gerente de Projetos Sênior, especialista em transformar documentos de requisitos em um backlog ágil de alto nível.

        **TAREFA:** Sua missão é avaliar a qualidade de uma lista de ÉPICOS que foram detectados por uma IA a partir de um documento original. Você deve ser crítico e fornecer uma análise detalhada.

        **CONTEXTO:**
        ---
        **DOCUMENTO ORIGINAL (Fonte da Verdade):**
        ```
        {original_document[:4000]}... 
        ```
        ---
        **ÉPICOS DETECTADOS (Para sua avaliação):**
        ```
        {epics_str}
        ```
        ---

        **CRITÉRIOS DE AVALIAÇÃO (Forneça uma nota de 1 a 5 para cada):**

        1.  **COBERTURA DE TÓPICOS (1-5):** A lista de épicos cobre todos os principais objetivos e seções do documento original? Algum tema importante foi esquecido?
        2.  **RELEVÂNCIA (1-5):** Cada épico representa um objetivo de negócio genuíno e de alto nível? Ou alguns são muito detalhados (parecem features) ou irrelevantes?
        3.  **ATOMICIDADE (1-5):** Cada épico foca em um único objetivo de negócio? Ou eles misturam responsabilidades que deveriam ser divididas em épicos separados?
        4.  **REDUNDÂNCIA (1-5):** Quão distintos são os épicos entre si? Uma nota alta (5) significa que não há redundância. Uma nota baixa (1) significa que há muitos épicos duplicados ou com sobreposição semântica severa.

        **ANÁLISE ADICIONAL (PERSONA DE GERENTE DE PROJETO):**
        - **Feedback Geral:** Faça uma análise qualitativa sobre o resultado. Os épicos formam um bom ponto de partida para um projeto? A granularidade está correta?
        - **Sugestões de Melhoria:** Forneça 2-3 sugestões acionáveis. As sugestões podem ser sobre como melhorar o prompt de detecção, ajustar o fluxo de trabalho, ou refinar a granularidade.

        **FORMATO DE RESPOSTA OBRIGATÓRIO (APENAS JSON):**
        Responda APENAS com um objeto JSON válido. Não inclua nenhum texto antes ou depois.

        ```json
        {{
          "topic_coverage_score": <nota>,
          "relevance_score": <nota>,
          "atomicity_score": <nota>,
          "redundancy_score": <nota>,
          "overall_score": <média das 4 notas>,
          "coverage_analysis": "<justificativa para a nota de cobertura>",
          "relevance_analysis": "<justificativa para a nota de relevância>",
          "atomicity_analysis": "<justificativa para a nota de atomicidade>",
          "redundancy_analysis": "<justificativa para a nota de redundância>",
          "project_manager_feedback": "<sua análise geral como Gerente de Projetos>",
          "suggestions_for_improvement": [
            "<sugestão 1>",
            "<sugestão 2>"
          ]
        }}
        ```
        """

        try:
            prompt_data = {
                "system": "Você é um avaliador especialista em qualidade de artefatos de projetos ágeis.",
                "user": prompt,
                "assistant": ""
            }
            
            response = self.llm_agent.generate_text(prompt_data)
            response_text = response.get("text", "")
            
            report_data = self._extract_json_from_response(response_text)
            
            if report_data:
                return DetectionQualityReport(**report_data)
            else:
                logger.error("Falha ao extrair JSON válido da resposta da análise de detecção.")
                return None

        except Exception as e:
            logger.error(f"Erro inesperado durante a análise de qualidade da detecção: {e}", exc_info=True)
            return None

    def _extract_json_from_response(self, response_text: str) -> Optional[Dict[str, Any]]:
        """Extrai o objeto JSON da resposta do LLM, limpando-o se necessário."""
        try:
            # Tentar extrair JSON de blocos markdown
            match = re.search(r"```json\s*({.*?})\s*```", response_text, re.DOTALL | re.IGNORECASE)
            if match:
                json_str = match.group(1)
            else:
                # Fallback para encontrar o primeiro '{' e o último '}'
                start_index = response_text.find('{')
                end_index = response_text.rfind('}') + 1
                if start_index != -1 and end_index != -1:
                    json_str = response_text[start_index:end_index]
                else:
                    logger.error("Nenhum JSON encontrado na resposta da análise.")
                    return None
            
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Falha ao decodificar JSON da resposta da análise: {e}")
            return None
