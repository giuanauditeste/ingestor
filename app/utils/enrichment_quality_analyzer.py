"""
Módulo de Análise de Qualidade para a Fase de Enriquecimento de Épicos
======================================================================

Este módulo utiliza um LLM como "juiz" para avaliar a qualidade
do processo de enriquecimento de um épico, focando em valor agregado,
consistência de escopo e fidelidade ao contexto.

Autor: AISYS Team
Data: 2024
"""

import logging
import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import re

from app.agents.llm_agent import LLMAgent

logger = logging.getLogger(__name__)

@dataclass
class EnrichmentQualityReport:
    """Estrutura do relatório de qualidade da fase de enriquecimento."""
    value_add_score: float         # Nota de 1-5
    scope_consistency_score: float # Nota de 1-5
    clarity_score: float           # Nota de 1-5
    context_fidelity_score: float  # Nota de 1-5
    overall_score: float           # Média das notas
    
    value_add_analysis: str        # Justificativa para a nota de valor agregado
    scope_consistency_analysis: str# Justificativa para a nota de consistência
    clarity_analysis: str          # Justificativa para a nota de clareza
    context_fidelity_analysis: str # Justificativa para a nota de fidelidade
    
    project_manager_feedback: str  # Análise geral da persona de GP
    suggestions_for_improvement: List[str] # Sugestões acionáveis

class EnrichmentQualityAnalyzer:
    """Analisador de qualidade para a fase de enriquecimento de épicos."""

    def __init__(self):
        self.llm_agent = LLMAgent()

    def analyze(
        self, 
        original_document: str, 
        original_epic: Dict[str, Any], 
        enriched_epic: Dict[str, Any]
    ) -> Optional[EnrichmentQualityReport]:
        """
        Avalia a qualidade de um épico enriquecido em comparação com sua versão original.

        Args:
            original_document: O texto completo original usado como fonte de contexto.
            original_epic: O épico bruto, como foi detectado inicialmente.
            enriched_epic: O mesmo épico após passar pelo processo de enriquecimento.

        Returns:
            Um `EnrichmentQualityReport` com a análise completa, ou `None` em caso de erro.
        """
        
        original_epic_str = f"Título: {original_epic.get('title', 'N/A')}\\nDescrição: {original_epic.get('description', 'N/A')}"
        enriched_epic_str = f"Título: {enriched_epic.get('title', 'N/A')}\\nDescrição: {enriched_epic.get('description', 'N/A')}\\nTags: {', '.join(enriched_epic.get('tags', []))}"

        prompt = f"""
        **PERSONA:** Você é um Product Owner (PO) Sênior, extremamente detalhista e focado em garantir que os artefatos do backlog sejam claros, consistentes e fiéis aos requisitos originais.

        **TAREFA:** Sua missão é avaliar a QUALIDADE DO ENRIQUECIMENTO de um épico. Uma IA pegou um "Épico Original" (simples) e, usando o "Documento Original" como contexto, o transformou em um "Épico Enriquecido" (detalhado). Você deve julgar se esse processo de enriquecimento foi bem-sucedido.

        **CONTEXTO:**
        ---
        **DOCUMENTO ORIGINAL (Fonte de Contexto):**
        ```
        {original_document[:4000]}...
        ```
        ---
        **ÉPICO ORIGINAL (Antes do Enriquecimento):**
        ```
        {original_epic_str}
        ```
        ---
        **ÉPICO ENRIQUECIDO (Resultado a ser avaliado):**
        ```
        {enriched_epic_str}
        ```
        ---

        **CRITÉRIOS DE AVALIAÇÃO (Forneça uma nota de 1 a 5 para cada):**

        1.  **VALOR AGREGADO (1-5):** A descrição enriquecida adicionou detalhes úteis e acionáveis (como funcionalidades chave, critérios de aceite) que não estavam no original? O enriquecimento tornou o épico mais claro e completo?
        2.  **CONSISTÊNCIA DE ESCOPO (1-5):** O enriquecimento se manteve dentro do escopo do épico original? Ou ele "vazou" e começou a descrever coisas que pertencem a outros temas do documento?
        3.  **CLAREZA E ESTRUTURA (1-5):** O resultado final está bem formatado (ex: Markdown), é fácil de ler e está bem estruturado? O título foi aprimorado de forma significativa?
        4.  **FIDELIDADE AO CONTEXTO (1-5):** As informações adicionadas são claramente baseadas no documento original? Ou a IA "alucinou" ou inventou detalhes que não têm fundamento no contexto fornecido?

        **ANÁLISE ADICIONAL (PERSONA DE PRODUCT OWNER):**
        - **Feedback Geral:** Como PO, você aprovaria este épico enriquecido para ir para o backlog? Ele está pronto para ser quebrado em features pela equipe ou precisa de mais trabalho?
        - **Sugestões de Melhoria:** Forneça 2-3 sugestões acionáveis para melhorar o processo de enriquecimento. Pode ser sobre o prompt, a estrutura da saída, ou a forma como o contexto é utilizado.

        **FORMATO DE RESPOSTA OBRIGATÓRIO (APENAS JSON):**
        Responda APENAS com um objeto JSON válido, sem nenhum texto antes ou depois.

        ```json
        {{
          "value_add_score": <nota>,
          "scope_consistency_score": <nota>,
          "clarity_score": <nota>,
          "context_fidelity_score": <nota>,
          "overall_score": <média das 4 notas>,
          "value_add_analysis": "<justificativa para a nota de valor agregado>",
          "scope_consistency_analysis": "<justificativa para a nota de consistência>",
          "clarity_analysis": "<justificativa para a nota de clareza>",
          "context_fidelity_analysis": "<justificativa para a nota de fidelidade>",
          "project_manager_feedback": "<sua análise geral como Product Owner>",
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
                return EnrichmentQualityReport(**report_data)
            else:
                logger.error("Falha ao extrair JSON válido da resposta da análise de enriquecimento.")
                return None

        except Exception as e:
            logger.error(f"Erro inesperado durante a análise de qualidade do enriquecimento: {e}", exc_info=True)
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
