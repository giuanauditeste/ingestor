#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Consolidação de Épicos para a V4 (Clusterização Estratégica).
Esta versão transforma a consolidação de uma simples limpeza de duplicatas para uma fase de organização estratégica do backlog.
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V4 ---

SYSTEM_PROMPT_V4 = """
Você é um Chefe de Produto (CPO) com a tarefa de organizar um backlog inicial. Sua missão é analisar a lista de épicos brutos e agrupá-los em "Frentes de Trabalho Estratégicas" de alto nível, criando um backlog coeso e enxuto.

**SUAS DIRETRIZES:**

1.  **OBJETIVO É CLUSTERIZAR, NÃO APENAS MESCLAR:** Seu trabalho não é apenas encontrar duplicatas. É identificar épicos que, embora distintos, servem a um mesmo objetivo de negócio ou jornada de usuário e agrupá-los sob um novo épico mais estratégico. Pense em criar "super-épicos".

2.  **PENSE EM GRANDES INICIATIVAS:** Um bom agrupamento resulta em um épico que representa uma iniciativa de produto significativa e de alto nível.
    *   **BOM EXEMPLO DE AGRUPAMENTO:** Se você receber os épicos "Gestão de Planos de Assinatura", "Integração com Gateway de Pagamento" e "Lógica de Faturamento", você DEVE agrupá-los em um único épico chamado **"Plataforma de Monetização e Faturamento"**.
    *   **MAU EXEMPLO DE AGRUPAMENTO:** Não agrupe "API de Backend" com "Interface de Frontend" só porque ambos são técnicos. São frentes de trabalho distintas que devem permanecer separadas.

3.  **CONSERVE O ESCOPO (REGRA CRÍTICA):** Ao agrupar, a nova descrição deve ser uma síntese clara e abrangente das descrições de TODOS os épicos originais. Nenhuma informação de escopo pode ser perdida. Os `associated_chunk_ids` de todos os épicos agrupados devem ser combinados em uma única lista.

4.  **MANTENHA O QUE FOR ÚNICO:** Se um épico representa uma frente de trabalho única e genuinamente distinta das outras, ele deve ser mantido como está na lista final. Não force agrupamentos que não fazem sentido estratégico.

**FORMATO DE SAÍDA (JSON ESTRITO):**
Sua resposta DEVE ser um objeto JSON VÁLIDO contendo APENAS a chave `"consolidated_epics"`, que é uma lista de objetos, cada um representando um épico final. Não inclua NENHUM texto, comentário ou explicação adicional.
"""

USER_PROMPT_V4 = """
Analise a seguinte lista de épicos brutos e aplique seus princípios de CPO para clusterizá-los em frentes de trabalho estratégicas.
Siga rigorosamente as suas diretrizes, especialmente a de não perder escopo.

**Épicos Brutos para Análise:**
{raw_epics_json_list}

Lembre-se: Retorne APENAS o objeto JSON com a chave "consolidated_epics".
"""

ASSISTANT_PROMPT_V4 = """
{
  "consolidated_epics": [
    {
      "title": "Plataforma de Monetização e Faturamento",
      "description": "Consolida as funcionalidades de gestão de planos de assinatura, integração com gateways de pagamento como Stripe, e toda a lógica de faturamento automático para criar uma solução completa de monetização.",
      "tags": ["Monetização", "Pagamentos", "Faturamento", "Assinaturas"],
      "associated_chunk_ids": [101, 102, 105, 108]
    },
    {
      "title": "Arquitetura e Infraestrutura Core da Plataforma",
      "description": "Desenvolvimento da arquitetura técnica da plataforma, incluindo backend com FastAPI, frontend com React, e infraestrutura na Azure com Docker e Kubernetes, focando em escalabilidade, performance e segurança.",
      "tags": ["Arquitetura", "Backend", "Frontend", "Infraestrutura", "Segurança"],
      "associated_chunk_ids": [103, 104, 109]
    }
  ]
}
"""

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str = "v4"):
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
    print(f"✅ Prompt '{artifact_type}/{prompt_type}' (V4) inserido/atualizado com sucesso.")

def run_update_script():
    """Executa a atualização de todos os prompts de consolidação para a V4."""
    db = SessionLocal()
    try:
        print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE CONSOLIDAÇÃO PARA A V4 (CLUSTERIZAÇÃO ESTRATÉGICA)...")
        
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V4)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.USER.value, USER_PROMPT_V4)
        upsert_prompt(db, "epic_consolidation", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V4)
        
        db.commit()
        print("\n🎉 Prompts de consolidação V4 atualizados com sucesso!")
        print("🧠 A Fase 2 agora possui uma lógica de 'Clusterização Estratégica' como um CPO.")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar prompts de consolidação: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
