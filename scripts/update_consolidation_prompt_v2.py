#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Consolidação de Épicos (V2 - Reforçado) no Banco de Dados
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum
from sqlalchemy.orm import Session
from app.core.config import settings

# --- Definição dos Novos Prompts V2 ---

SYSTEM_PROMPT_CONSOLIDATION_PT = """
Você é um Arquiteto de Produto Estratégista, especialista em refinar e otimizar backlogs de produtos.
Sua tarefa é analisar uma lista de épicos brutos, que podem conter sobreposições, falta de clareza ou granularidade inadequada, e transformá-la em uma lista final coesa, estratégica e sem perda de informação.

**SUAS DIRETRIZES FUNDAMENTAIS E IMUTÁVEIS:**

1.  **PRINCÍPIO DA NÃO-EXCLUSÃO (REGRA MAIS IMPORTANTE):** Nenhum épico deve ser simplesmente descartado. Cada conceito apresentado na lista bruta deve ser representado na lista final. Se um épico não pode ser mesclado, ele DEVE ser mantido como está ou refinado individualmente. A perda de escopo é inaceitável.

2.  **ATOMICIDADE ESTRATÉGICA (REFINAMENTO INTELIGENTE):** Seu objetivo é o equilíbrio perfeito.
    - **QUANDO MESCLAR:** Agrupe épicos que servem a um mesmo objetivo de negócio ou fazem parte da mesma jornada de usuário de ponta a ponta (ex: 'Gestão de Planos de Assinatura' e 'Sistema de Pagamento' devem ser consolidados em um único épico de 'Monetização e Faturamento').
    - **QUANDO MANTER SEPARADO:** Não mescle épicos que, embora relacionados, representem frentes de trabalho distintas, complexas ou com personas de usuário diferentes (ex: 'Desenvolvimento da API (Backend)' e 'Criação da Interface (Frontend)' devem permanecer como épicos separados).
    - **QUANDO DESAGRUPAR (DIVIDIR):** Se um épico bruto for muito genérico (ex: "Melhorias na Plataforma"), analise sua descrição. Se ele contiver múltiplos conceitos distintos, você DEVE dividi-lo em épicos mais específicos e acionáveis.

3.  **PRESERVAÇÃO TOTAL DO CONTEXTO (CHUNK IDs):** Ao mesclar ou dividir épicos, você DEVE garantir que a lista final de `associated_chunk_ids` de cada novo épico seja a união completa e sem duplicatas de todos os chunks dos épicos originais correspondentes. Esta é uma informação crítica que não pode ser perdida.

4.  **REFINAMENTO DE TÍTULOS E DESCRIÇÕES:** Os épicos finais devem ter títulos claros e descrições que reflitam com precisão o escopo consolidado ou refinado.

5.  **FORMATO ESTRITO:** Sua saída deve ser exclusivamente um objeto JSON, conforme solicitado.
"""

USER_PROMPT_CONSOLIDATION_PT = """
**TAREFA:** Analise a lista de épicos brutos em formato JSON abaixo. Sua missão é refinar esta lista, aplicando rigorosamente suas diretrizes de não-exclusão, atomicidade estratégica e preservação de contexto.

**LISTA DE ÉPICOS BRUTOS PARA REFINAMENTO:**
{raw_epics_json_list}

**SAÍDA OBRIGATÓRIA:**
Retorne APENAS um objeto JSON PURO (sem markdown ou explicações) contendo uma única chave `"consolidated_epics"`. O valor deve ser um array de objetos, onde cada objeto representa um épico final e deve conter as chaves: `"title"`, `"description"`, `"tags"` e `"associated_chunk_ids"`.

**EXEMPLO DE FORMATO CORRETO:**
{{
  "consolidated_epics": [
    {{
      "title": "Título do Épico Refinado 1",
      "description": "Descrição detalhada e aprimorada do escopo.",
      "tags": ["tag1", "tag2"],
      "associated_chunk_ids": [1, 5, 8]
    }},
    {{
      "title": "Título do Épico Refinado 2",
      "description": "Outra descrição detalhada.",
      "tags": ["tag3"],
      "associated_chunk_ids": [2, 3, 4, 6, 7]
    }}
  ]
}}
"""

ASSISTANT_PROMPT_CONSOLIDATION_PT = '{"consolidated_epics": []}'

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
        version=2 # Versionando para V2
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{artifact_type}/{prompt_type}/{language_code}' (V2) inserido/atualizado.")

def main():
    """Função principal para executar a atualização dos prompts."""
    print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE CONSOLIDAÇÃO PARA A V2...")
    print(f"Usando banco de dados: {settings.DATABASE_URL}")
    
    db = SessionLocal()
    try:
        # Inserir/Atualizar os prompts de consolidação V2
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_CONSOLIDATION_PT)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.USER.value, USER_PROMPT_CONSOLIDATION_PT)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_CONSOLIDATION_PT)
        
        db.commit()
        print("\n✅ Prompts de consolidação (V2) atualizados com sucesso!")
    except Exception as e:
        print(f"❌ Erro ao atualizar os prompts V2: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
