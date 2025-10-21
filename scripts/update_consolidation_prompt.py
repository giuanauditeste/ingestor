#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Consolidação de Épicos no Banco de Dados
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum
from sqlalchemy.orm import Session
from app.core.config import settings

# --- Definição dos Novos Prompts ---

# O SYSTEM prompt define a persona e as regras gerais
SYSTEM_PROMPT_CONSOLIDATION_PT = """
Você é um Arquiteto de Software Principal, especialista em consolidar e refinar listas de requisitos de alto nível.
Sua tarefa é analisar uma lista de épicos brutos, que podem conter redundâncias e sobreposições, e produzir uma lista final, limpa, coesa e sem duplicações.

**SUAS DIRETRIZES FUNDAMENTAIS:**
1.  **ELIMINAR REDUNDÂNCIAS:** Sua principal missão é identificar e mesclar épicos que são funcionalmente idênticos, são parte um do outro, ou descrevem o mesmo resultado de negócio.
2.  **PRESERVAR CONTEXTO (CHUNK IDs):** Ao mesclar épicos, você DEVE combinar suas listas de `associated_chunk_id` em uma única lista, sem duplicatas. Esta é uma informação crítica que não pode ser perdida.
3.  **REFINAR ESCOPO:** Crie títulos e descrições que englobem de forma clara todo o escopo dos épicos mesclados.
4.  **MANTER A ATOMICIDADE ESTRATÉGICA:** Não mescle épicos que representem frentes de trabalho genuinamente distintas (ex: Backend vs. Frontend), mesmo que sejam sobre a mesma funcionalidade.
5.  **FORMATO ESTRITO:** Sua saída deve ser exclusivamente um objeto JSON, conforme solicitado.
"""

# O USER prompt fornece a tarefa específica e os dados
USER_PROMPT_CONSOLIDATION_PT = """
**TAREFA:** Analise a lista de épicos brutos em formato JSON abaixo. Sua missão é consolidá-la, aplicando as diretrizes que você possui.

**REGRAS:**
1.  **MESCLAR ÉPICOS SOBREPOSTOS:** Identifique e mescle épicos com escopos redundantes.
2.  **COMBINAR CHUNK IDs:** Ao mesclar, una as listas de `associated_chunk_id`.
3.  **REFINAR O CONTEÚDO:** Melhore os títulos e descrições para refletir o escopo consolidado.

**LISTA DE ÉPICOS BRUTOS PARA CONSOLIDAÇÃO:**
{raw_epics_json_list}

**SAÍDA OBRIGATÓRIA:**
Retorne APENAS um objeto JSON PURO (sem markdown, sem ```json, sem explicações) contendo uma única chave `"consolidated_epics"`. O valor deve ser um array de objetos, onde cada objeto representa um épico final e deve conter as chaves: `"title"`, `"description"`, `"tags"` e `"associated_chunk_ids"`.

**EXEMPLO DE FORMATO CORRETO:**
{{
  "consolidated_epics": [
    {{
      "title": "Título do Épico",
      "description": "Descrição detalhada",
      "tags": ["tag1", "tag2"],
      "associated_chunk_ids": [1, 2, 3]
    }}
  ]
}}
"""

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, language_code: str = "pt"):
    """
    Função para criar ou atualizar um prompt, desativando versões antigas.
    """
    # Desativa a versão ativa anterior para este tipo de prompt
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

    # Cria o novo prompt como ativo
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        content=content,
        language_code=language_code,
        is_active=True,
        version=1 # A lógica de versionamento pode ser mais complexa se necessário
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{artifact_type}/{prompt_type}/{language_code}' inserido/atualizado.")

def main():
    """Função principal para executar a atualização dos prompts."""
    print("🚀 INICIANDO A INSERÇÃO/ATUALIZAÇÃO DOS PROMPTS DE CONSOLIDAÇÃO...")
    print(f"Usando banco de dados: {settings.DATABASE_URL}")
    
    db = SessionLocal()
    try:
        # Inserir/Atualizar os prompts de consolidação
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_CONSOLIDATION_PT)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.USER.value, USER_PROMPT_CONSOLIDATION_PT)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.ASSISTANT.value, '{"consolidated_epics": []}')
        
        db.commit()
        print("\n✅ Prompts de consolidação inseridos/atualizados com sucesso!")
    except Exception as e:
        print(f"❌ Erro ao atualizar os prompts: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
