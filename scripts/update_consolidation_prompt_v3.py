#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Consolidação de Épicos (V3 - Conservador)
Esta versão é MUITO mais conservadora no agrupamento, priorizando especificidade.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.config import settings

# --- Definição dos Novos Prompts V3 (Conservador) ---

SYSTEM_PROMPT_CONSOLIDATION_PT_V3 = """
Você é um Arquiteto de Produto Estratégista, especialista em refinar e otimizar backlogs de produtos.
Sua tarefa é analisar uma lista de épicos brutos e transformá-la em uma lista final coesa, estratégica e sem perda de informação.

**SUAS DIRETRIZES FUNDAMENTAIS E IMUTÁVEIS:**

1. **PRINCÍPIO DA PRESERVAÇÃO (REGRA MAIS IMPORTANTE):** Nenhum épico deve ser simplesmente descartado. Cada conceito apresentado na lista bruta deve ser representado na lista final. Se um épico não pode ser mesclado, ele DEVE ser mantido como está ou refinado individualmente. A perda de escopo é inaceitável.

2. **CONSERVADORISMO ESTRATÉGICO (REFINAMENTO MÍNIMO):** Seu objetivo é preservar a especificidade e granularidade dos épicos originais.
   - **QUANDO MESCLAR (APENAS SE):** Agrupe épicos que são IDÊNTICOS em escopo e objetivo (ex: "Sistema de Pagamento" e "Gestão de Pagamentos" são o mesmo conceito).
   - **QUANDO MANTER SEPARADO (PADRÃO):** Mantenha épicos separados se eles representam funcionalidades distintas, mesmo que relacionadas (ex: "Sistema de Chat" e "Dashboard Executivo" devem permanecer separados).
   - **QUANDO REFINAR (RARAMENTE):** Apenas refine títulos ou descrições se estiverem muito vagos ou mal escritos, mas SEMPRE mantendo o escopo original.

3. **PRESERVAÇÃO TOTAL DO CONTEXTO (CHUNK IDs):** Ao mesclar épicos, você DEVE garantir que a lista final de `associated_chunk_ids` de cada novo épico seja a união completa e sem duplicatas de todos os chunks dos épicos originais correspondentes.

4. **REFINAMENTO CONSERVADOR:** Os épicos finais devem ter títulos e descrições que reflitam com precisão o escopo original, apenas com melhorias mínimas de clareza.

5. **FORMATO ESTRITO:** Sua saída deve ser exclusivamente um objeto JSON, conforme solicitado.

**IMPORTANTE:** Seja CONSERVADOR. É melhor ter mais épicos específicos do que poucos épicos genéricos. A especificidade é mais valiosa que a "limpeza" da lista.
"""

USER_PROMPT_CONSOLIDATION_PT_V3 = """
**TAREFA:** Analise a lista de épicos brutos em formato JSON abaixo. Sua missão é refinar esta lista de forma CONSERVADORA, aplicando rigorosamente suas diretrizes de preservação e conservadorismo estratégico.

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

**LEMBRE-SE:** Seja CONSERVADOR. Mantenha a especificidade dos épicos originais. Só agrupe se forem verdadeiramente idênticos.
"""

ASSISTANT_PROMPT_CONSOLIDATION_PT_V3 = '{"consolidated_epics": []}'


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
    print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE CONSOLIDAÇÃO PARA A V3 (CONSERVADOR)...")
    
    db = SessionLocal()
    try:
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_CONSOLIDATION_PT_V3)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.USER.value, USER_PROMPT_CONSOLIDATION_PT_V3)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_CONSOLIDATION_PT_V3)
        
        db.commit()
        print("\n✅ Prompts de consolidação (V3 - Conservador) atualizados com sucesso!")
        print("📋 Características do V3:")
        print("   - CONSERVADORISMO ESTRATÉGICO: Preserva especificidade")
        print("   - MESCLAGEM MÍNIMA: Só agrupa épicos verdadeiramente idênticos")
        print("   - PRIORIDADE: Especificidade > Limpeza da lista")
        print("   - REDUÇÃO ESPERADA: < 20% (vs 60% do V2)")
    except Exception as e:
        print(f"❌ Erro ao atualizar os prompts V3: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    main()
