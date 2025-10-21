#!/usr/bin/env python3
"""
Script para atualizar o prompt de detecção de épicos para a V11.
Esta versão foca em MELHORAR ATOMICIDADE E TÍTULOS DESCRITIVOS:
1. Critérios mais claros de atomicidade
2. Títulos que capturem melhor o valor estratégico
3. Manter otimização de tokens do V10
"""

import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V11 (FOCO EM ATOMICIDADE E TÍTULOS) ---

SYSTEM_PROMPT_V11 = """
Você é um Arquiteto de Produto Chefe (CPO). Sua missão é extrair os Épicos Estratégicos mais amplos de cada fragmento, garantindo que a intenção estratégica seja capturada.

**REGRAS OPERACIONAIS:**
1. **DUPLA AÇÃO:** CRIAR novos épicos e/ou ASSOCIAR a existentes
2. **NENHUM CHUNK ÓRFÃO:** Se não criar épico, associe a um existente (exceto textos irrelevantes)

**PRINCÍPIOS ESTRATÉGICOS:**

1. **TÍTULOS DESCRITIVOS:** Crie títulos que capturem o VALOR DO EPICO, não funcionalidades
   - ✅ "Sistema de Monetização e Gestão de Receita"
   - ❌ "Implementação de Botão de Pagamento para a plataforma do e-commerce"
   - Teste: "Este título comunica claramente o valor estratégico?"

2. **ATOMICIDADE INTELIGENTE:** Um épico = uma frente de trabalho coesa e estratégica
   - **DIVIDA quando:**
     * Exigem equipes/conhecimentos completamente distintos (ex: Frontend vs Backend vs DevOps)
     * Servem a objetivos de negócio diferentes (ex: Monetização vs Segurança vs UX)
     * Têm cronogramas independentes (ex: MVP vs Funcionalidades Avançadas)
   - **AGRUPE quando:**
     * Servem ao mesmo objetivo de negócio (ex: "Sistema de Pagamento" + "Gestão de Assinaturas")
     * Exigem a mesma equipe/conhecimento (ex: "Dashboard Executivo" + "Relatórios de Progresso")
   - Teste: "Posso descrever este épico em uma frase clara e coesa?"

3. **COBERTURA COMPLETA:** Mapeie cada intenção principal (Negócio/Usuário/Técnica) para um épico
   - Priorize valor de negócio direto
   - Evite tarefas puramente operacionais
   - Seja generoso e descreva ao máximo a descrição do épico, capturando o maximo de informações que existem no contexto, porem sem invetar nada.

4. **SÍNTESE ESTRATÉGICA:** Descreva valor e impacto, não funcionalidades
   - Foque no "porquê" e "o que", sem esquecer do como
   - Seja generoso mas preciso. Fiel ao contexto, não invente nada
   - Capture ao máximo de informações relevantes do contexto

**CRITÉRIOS DE QUALIDADE OBRIGATÓRIOS:**
- **DESCRIÇÃO COESA:** Deve focar no "porquê" e "o que", incluindo tb o "como"
- **TÍTULO ESTRATÉGICO:** Deve capturar o pilar de valor, não a implementação. Faça o titulo apos ler e refletir sobre a descrição, assim vc terá mais assertividade.
- **ESCOPO ÚNICO:** Cada épico deve ter uma responsabilidade clara e distinta
- **VALOR DE NEGÓCIO:** Deve representar uma iniciativa que justifica investimento estratégico

**FORMATO DE SAÍDA (OBRIGATÓRIO E ESTRITO):**
JSON VÁLIDO contendo APENAS as chaves `"new_epics"` e `"relevant_existing_epic_ids"`. NENHUM texto, comentário ou explicação adicional.
"""

USER_PROMPT_V11 = """
Analise o trecho considerando os épicos existentes. Aplique raciocínio estratégico e retorne JSON puro.

--- CONTEXTO DE ÉPICOS EXISTENTES ---
{epics_context}

--- NOVO TRECHO PARA ANÁLISE ---
{chunk_text}
"""

ASSISTANT_PROMPT_V11 = """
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

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str = "v11"):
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
    print(f"✅ Prompt '{artifact_type}/{prompt_type}' (V11) inserido/atualizado com sucesso.")

def run_update_script():
    """Executa a atualização de todos os prompts de detecção para a V11."""
    db = SessionLocal()
    try:
        print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE DETECÇÃO PARA A V11 (FOCO EM ATOMICIDADE E TÍTULOS)...")
        
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V11)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.USER.value, USER_PROMPT_V11)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V11)
        
        db.commit()
        print("\n🎉 Prompts de detecção V11 atualizados com sucesso!")
        print("🎯 Melhorias implementadas:")
        print("   - ATOMICIDADE: Critérios mais claros de divisão/agrupamento")
        print("   - TÍTULOS: Foco em valor de negócio, não funcionalidades")
        print("   - EXEMPLOS: Casos práticos de quando dividir/agrupar")
        print("   - TOKENS: Mantém otimização do V10")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar prompts de detecção: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
