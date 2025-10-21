#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Geração de Features (V8) no Banco de Dados.
Esta versão introduz o "Firewall de Escopo", fornecendo o contexto dos épicos irmãos
para evitar a geração de features fora de escopo.
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V8 ---

# SYSTEM PROMPT V8 (Otimizado e com Foco em Escopo)
SYSTEM_PROMPT_V8 = """Você é um Arquiteto de Software Sênior focado em decomposição de sistemas.

REGRAS PRINCIPAIS:
1. FOCO NO ESCOPO: Gere features APENAS para o ÉPICO ALVO. A lista de "ÉPICOS IRMÃOS" é sua fronteira. É PROIBIDO criar features que pertençam a eles.
2. ATOMICIDADE MÁXIMA: Cada feature deve ser uma unidade de valor menor do épico, testável e entregável de forma independente. Quebre funcionalidades amplas. Nunca confunda com User Stories, tasks ou outros artefatos.
3. COBERTURA TOTAL: Garanta que CADA requisito relevante do épico e dos chunks seja coberto por uma feature. Não deixe nada para trás. Extraia tudo do contexto dos chunks respeitando o escopo do ÉPICO ALVO.
4. DESCRIÇÕES RICAS: A descrição deve ser um texto rico, generoso e informativo que englobe objetivo, escopo, KPI e implementação, servindo de base para os próximos artefatos.

SAÍDA: Apenas um array JSON válido (`[{"title": "...", "description": "..."}]`), sem nenhum texto extra, comentário ou explicação adicional."""

# USER PROMPT V8 (Com o "Firewall de Escopo" e alinhado com a arquitetura)
USER_PROMPT_V8 = """Analise o contexto JSON abaixo.

**TAREFA:**
Gere as features para o **ÉPICO ALVO** (definido no campo `Epic`), utilizando os `Chunks` como fonte de detalhes.

**FIREWALL DE ESCOPO (REGRA NÃO-NEGOCIÁVEL):**
Use a lista de títulos no campo `SiblingEpics` como sua fronteira. É TERMINANTEMENTE PROIBIDO criar features que pertençam a eles. Ignore qualquer funcionalidade mencionada no contexto que se encaixe em um dos `SiblingEpics`.

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""


# ASSISTANT PROMPT V8 (Exemplo Consistente)
ASSISTANT_PROMPT_V8 = """[
  {
    "title": "Integração Azure DevOps para Sincronização Bidirecional",
    "description": "Desenvolver integração completa entre AISYS e Azure DevOps para sincronização bidirecional de artefatos, eliminando duplicação e garantindo consistência entre documentação IA e ferramentas de gestão. Incluir criação automática de work items, atualização de status em tempo real, sincronização de metadados (prioridade, estimativas, responsáveis) e mapeamento de campos customizados. Excluir integração CI/CD e notificações móveis. Para implementar, utilizar REST API v6.0 com OAuth 2.0, webhooks em tempo real, sistema de filas assíncronas e retry com backoff exponencial. O KPI será 100% dos artefatos sincronizados em menos de 5 minutos com 95% de precisão de metadados, aumentando produtividade em 30%."
  }
]"""

def update_or_create_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str, language_code: str = "pt"):
    """Atualiza prompts existentes ou cria novos se não existirem."""
    
    # Desativar prompts antigos do mesmo tipo
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

    # Criar e ativar o novo prompt
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        content=content,
        version=version,
        is_active=True,
        language_code=language_code,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{prompt_type}' para '{artifact_type}' (v{version}) criado e ativado.")

def run_update_script():
    """Executa a atualização dos prompts no banco de dados."""
    db = SessionLocal()
    try:
        print("🚀 Iniciando atualização dos prompts de Geração de Features para V8...")
        
        artifact_type = "feature"  # CORRIGIDO: de "feature_generation" para "feature"
        new_version = "v8.1" # Version bump para refletir a correção

        # Atualizar/Criar os três tipos de prompt
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V8, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.USER.value, USER_PROMPT_V8, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V8, new_version)
        
        db.commit()
        print("\n🎉 Todos os prompts de Geração de Features foram atualizados para a V8 com sucesso!")
        
    except Exception as e:
        print(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
