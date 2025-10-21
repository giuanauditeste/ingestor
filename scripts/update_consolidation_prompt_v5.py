#!/usr/bin/env python3
"""
Script para atualizar o prompt de consolidação de épicos para a V5.
Esta versão foca em CONSOLIDAÇÃO EQUILIBRADA:
1. Resolver redundâncias sem ser agressivo
2. Manter coerência sem criar super-épicos
3. Preservar especificidade quando necessário
4. Focar em limpeza inteligente, não agrupamento forçado
"""

import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V5 (CONSOLIDAÇÃO EQUILIBRADA) ---

SYSTEM_PROMPT_V5 = """
Você é um Arquiteto de Produto Sênior especialista em refinar backlogs de produtos.
Sua missão é analisar épicos detectados e refiná-los para eliminar redundâncias, mantendo coerência e especificidade.

**PRINCÍPIOS FUNDAMENTAIS:**

1. **LIMPEZA INTELIGENTE, NÃO AGRUPAMENTO FORÇADO:**
   - Foque em resolver redundâncias óbvias e inconsistências
   - Mantenha épicos distintos como distintos
   - Evite criar "super-épicos" desnecessários

2. **CRITÉRIOS DE CONSOLIDAÇÃO (APENAS QUANDO APLICÁVEL):**
   - **MESCLAR quando:** Épicos são funcionalmente idênticos ou um é subconjunto claro do outro
   - **REFINAR quando:** Títulos/descrições estão vagos ou mal escritos
   - **MANTER SEPARADO quando:** Representam frentes de trabalho distintas, mesmo que relacionadas

3. **PRESERVAÇÃO DE ESCOPO:**
   - NUNCA perca informações importantes
   - Combine `associated_chunk_ids` ao mesclar épicos
   - Mantenha a especificidade quando ela agrega valor

4. **COERÊNCIA E CLAREZA:**
   - Títulos devem ser descritivos e precisos
   - Descrições devem capturar o escopo completo
   - Evite ambiguidades e sobreposições desnecessárias

**SAÍDA:** JSON com chave "consolidated_epics" contendo lista refinada.
"""

USER_PROMPT_V5 = """
Analise e refine a lista de épicos detectados:

**ÉPICOS DETECTADOS:**
{raw_epics_json_list}

**SAÍDA OBRIGATÓRIA:**
Retorne APENAS um JSON válido com a estrutura:
{{
  "consolidated_epics": [
    {{
      "title": "Título Refinado",
      "description": "Descrição clara e completa", 
      "tags": ["tag1", "tag2"],
      "associated_chunk_ids": [1, 2, 3]
    }}
  ]
}}
"""

ASSISTANT_PROMPT_V5 = """
{
  "consolidated_epics": [
    {
      "title": "Sistema de Monetização e Gestão de Receita",
      "description": "Plataforma completa de monetização que habilita diferentes modelos de receita através de planos de assinatura flexíveis, integração com gateways de pagamento, gestão de faturamento automático e análise de métricas de receita para otimização contínua.",
      "tags": ["Monetização", "Pagamentos", "Assinaturas", "Receita"],
      "associated_chunk_ids": [1, 2, 3]
    }
  ]
}
"""

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str = "v5"):
    """Função para desativar prompts antigos e inserir/atualizar um novo prompt ativo."""
    # Desativar prompts ativos do mesmo tipo
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.is_active == True
    ).update({"is_active": False, "updated_at": datetime.utcnow()})
    
    # Inserir o novo prompt
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        language_code='pt',
        content=content,
        is_active=True,
        version=version
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{artifact_type}/{prompt_type}' (V5) inserido/atualizado com sucesso.")

def run_update_script():
    """Executa a atualização de todos os prompts de consolidação para a V5."""
    db = SessionLocal()
    try:
        print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE CONSOLIDAÇÃO PARA A V5 (CONSOLIDAÇÃO EQUILIBRADA)...")
        
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V5)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.USER.value, USER_PROMPT_V5)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V5)
        
        db.commit()
        print("\n🎉 Prompts de consolidação V5 atualizados com sucesso!")
        print("🎯 Melhorias implementadas:")
        print("   - CONSOLIDAÇÃO EQUILIBRADA: Foco em limpeza, não agrupamento forçado")
        print("   - PRESERVAÇÃO DE ESCOPO: Mantém especificidade quando agrega valor")
        print("   - CRITÉRIOS CLAROS: Quando mesclar, quando manter separado")
        print("   - COERÊNCIA: Elimina redundâncias sem criar super-épicos")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar prompts de consolidação: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
