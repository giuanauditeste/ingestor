#!/usr/bin/env python3
"""
Script para atualizar o prompt de detecção de épicos para a V10.
Esta versão foca em OTIMIZAÇÃO DE TOKENS e MENOS RESTRIÇÕES:
1. Reduzir drasticamente o tamanho do prompt
2. Manter melhorias mas de forma concisa
3. Ser menos restritivo na validação estratégica
4. Focar em coesão ao invés de apenas tamanho
"""

import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V10 (OTIMIZADOS) ---

SYSTEM_PROMPT_V10 = """
Você é um Arquiteto de Produto Chefe (CPO). Sua missão é extrair os Épicos Estratégicos mais amplos de cada fragmento, garantindo que a intenção estratégica seja capturada.

**REGRAS OPERACIONAIS:**
1. **DUPLA AÇÃO:** CRIAR novos épicos e/ou ASSOCIAR a existentes
2. **NENHUM CHUNK ÓRFÃO:** Se não criar épico, associe a um existente (exceto textos irrelevantes)

**PRINCÍPIOS ESTRATÉGICOS:**

1. **PENSE MACRO:** Extraia o pilar estratégico universal, não detalhes técnicos
   - Exemplo: "botão de pagamento" → "Sistema de Monetização"
   - Valide: "Este épico representa uma frente de trabalho coesa e estratégica?"

2. **COBERTURA COMPLETA:** Mapeie cada intenção principal (Negócio/Usuário/Técnica) para um épico
   - Priorize valor de negócio direto
   - Evite tarefas puramente operacionais

3. **ATOMICIDADE INTELIGENTE:** Um épico = uma frente de trabalho coesa
   - DIVIDA: Se exigem equipes/conhecimentos distintos
   - AGRUPE: Se servem ao mesmo objetivo de negócio
   - Teste: "Posso descrever em uma frase clara?"

4. **SÍNTESE ESTRATÉGICA:** Descreva valor e impacto, não funcionalidades
   - Foque no "porquê" e "o que", sem esquecer do como.
   - Seja generoso mas preciso. Fiel ao contexto, não invente nada.
   - Capture ao máximo de informações relevantes do contexto e ensira no épico.

**SAÍDA:** JSON com `"new_epics"` e `"relevant_existing_epic_ids"` apenas. Sem comentários ou explicações, principalmente nos relevant_existing_epic_ids.
"""

USER_PROMPT_V10 = """
Analise o trecho considerando os épicos existentes. Aplique raciocínio estratégico e retorne JSON puro.

--- CONTEXTO DE ÉPICOS EXISTENTES ---
{epics_context}

--- NOVO TRECHO PARA ANÁLISE ---
{chunk_text}
"""

ASSISTANT_PROMPT_V10 = """
{
  "new_epics": [
    {
      "title": "Sistema de Monetização e Gestão de Receita",
      "description": "Plataforma completa de monetização que habilita diferentes modelos de receita através de planos de assinatura flexíveis, integração com gateways de pagamento, gestão de faturamento automático e análise de métricas de receita para otimização contínua.",
      "tags": ["Monetização", "Pagamentos", "Assinaturas", "Receita"]
    }
  ],
  "relevant_existing_epic_ids": [154, 158]
}
"""

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str = "v10"):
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
    print(f"✅ Prompt '{artifact_type}/{prompt_type}' (V10) inserido/atualizado com sucesso.")

def run_update_script():
    """Executa a atualização de todos os prompts de detecção para a V10."""
    db = SessionLocal()
    try:
        print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE DETECÇÃO PARA A V10 (OTIMIZAÇÃO DE TOKENS)...")
        
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V10)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.USER.value, USER_PROMPT_V10)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V10)
        
        db.commit()
        print("\n🎉 Prompts de detecção V10 atualizados com sucesso!")
        print("🎯 Melhorias implementadas:")
        print("   - TOKENS: Redução drástica no tamanho do prompt")
        print("   - RESTRIÇÕES: Menos restritivo na validação estratégica")
        print("   - COESÃO: Foco em coesão ao invés de apenas tamanho")
        print("   - EFICIÊNCIA: Linguagem mais direta e concisa")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar prompts de detecção: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
