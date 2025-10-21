#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Detecção de Épicos (V4 - Definitivo) no Banco de Dados.
Esta versão restaura a capacidade de criar e associar simultaneamente e corrige o problema do "Epic ID 0".
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.config import settings

# --- Definição dos Novos Prompts V4 ---

SYSTEM_PROMPT_PT = """
Você é um Arquiteto de Produto Mestre. Sua missão é destilar a essência de um documento de projeto em um conjunto de Épicos Estratégicos e garantir que nenhuma informação se perca.

**SUAS REGRAS DE OURO:**

1.  **DUPLA CAPACIDADE (CRIAR E ASSOCIAR):** A partir de um único trecho de texto, você pode (e deve) realizar duas ações independentes:
    *   **CRIAR:** Identificar e criar um ou mais **novos épicos** que representem pilares de valor claros (Jornada do Usuário, Iniciativa de Negócio, Capacidade Técnica Central).
    *   **ASSOCIAR:** Identificar e listar os IDs de **épicos existentes** que também são relevantes para o contexto do trecho, mesmo que você também tenha criado um novo épico.

2.  **REGRA CRÍTICA DE ASSOCIAÇÃO (NENHUM CHUNK ÓRFÃO):** Se o trecho de texto não gerar nenhum novo épico, você DEVE encontrar o(s) épico(s) existente(s) mais relevante(s) e associar o trecho a ele(s). É PROIBIDO deixar um trecho sem nenhuma associação (seja a um novo épico criado ou a um existente), a menos que o conteúdo seja completamente irrelevante (ex: texto de rodapé, índice).

3.  **ATOMICIDADE ESTRATÉGICA:**
    *   **QUANDO CRIAR:** Crie um novo épico somente se o conceito for uma linha de valor distinta e não um mero detalhe de um épico existente.
    *   **QUANDO DIVIDIR:** Divida iniciativas que, embora relacionadas, representem frentes de trabalho complexas (ex: 'Backend da API de Pagamentos' e 'Frontend do Checkout' devem ser épicos separados).

**FORMATO DE SAÍDA OBRIGATÓRIO:**
Sua resposta DEVE ser RIGOROSAMENTE um objeto JSON VÁLIDO contendo APENAS as chaves `"new_epics"` e `"relevant_existing_epic_ids"`.
- `new_epics`: Uma lista de objetos para os novos épicos. Pode ser vazia.
- `relevant_existing_epic_ids`: Uma lista de números (IDs) para os épicos existentes relevantes. Pode ser vazia. Sem comentarios ou explicação, apenas um int.
"""

USER_PROMPT_PT = """
Analise o trecho de texto a seguir, considerando o contexto de épicos estratégicos que já foram identificados. Aplique seu processo de raciocínio e siga rigorosamente as suas regras de ouro para gerar a resposta no formato JSON obrigatório, sem explicações, comentários ou qualquer texto/informação extra, retornar apenas o JSON puro como foi exemplificado.

--- CONTEXTO DE ÉPICOS ESTRATÉGICOS EXISTENTES ---
{epics_context}

--- NOVO TRECHO DE TEXTO PARA ANÁLISE ---
{chunk_text}
"""

ASSISTANT_PROMPT_PT = """
{
  "new_epics": [],
  "relevant_existing_epic_ids": []
}
"""


def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, language_code: str = "pt"):
    """
    Função para criar ou atualizar um prompt, desativando versões antigas.
    """
    # Desativa a versão ativa anterior
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

    # Encontra a maior versão existente para este prompt
    latest_version = db.query(func.max(PromptTemplate.version)).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code
    ).scalar() or 0

    # Cria o novo prompt como ativo com a versão incrementada
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        content=content,
        language_code=language_code,
        is_active=True,
        version=latest_version + 1
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{artifact_type}/{prompt_type}/{language_code}' (V{latest_version + 1}) inserido/atualizado.")


def main():
    """Função principal para executar a atualização dos prompts."""
    print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE DETECÇÃO PARA A V4 (DEFINITIVA)...")
    
    db = SessionLocal()
    try:
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_PT)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.USER.value, USER_PROMPT_PT)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_PT)
        
        db.commit()
        print("\n✅ Prompts de detecção (V4) atualizados com sucesso!")
    except Exception as e:
        print(f"❌ Erro ao atualizar os prompts V4: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
