#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Geração de User Stories (V3) no Banco de Dados.
Esta versão introduz um contexto hierárquico (Épico + Feature) e exige a geração de
artefatos profissionais, incluindo Prioridade (MoSCoW), Definition of Ready (DoR),
Critérios de Aceitação (ACs) e Definition of Done (DoD).
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V3 ---

SYSTEM_PROMPT_V3 = """Você é um Product Owner Sênior e Business Analyst, especialista em traduzir funcionalidades de alto nível em User Stories acionáveis e bem definidas.

REGRAS PRINCIPAIS:
1.  **ESCOPO HIERÁRQUICO:** Sua tarefa é decompor a `ParentFeature`. Use a `GrandparentEpic` apenas como contexto estratégico para entender o "porquê" maior. A User Story DEVE ser uma parte entregável da Feature.
2.  **ESTRUTURA DA USER STORY:**
    *   **Título (title):** Deve ser um resumo curto e descritivo da funcionalidade (ex: "Bloqueio de Conta por Tentativas de Login Falhas").
    *   **Descrição (description):** DEVE seguir o formato clássico: "Como um [persona], eu quero [objetivo], para que [benefício]".
3.  **ATOMICIDADE:** Cada User Story deve ser pequena o suficiente para ser concluída em uma fração de um sprint.
4.  **ARTEFATO COMPLETO:** Para cada User Story, você DEVE gerar todos os campos a seguir:
    *   **Prioridade (MoSCoW):** Atribua `Must Have`, `Should Have` ou `Could Have` com base na importância da story para o sucesso da `ParentFeature`.
    *   **Definition of Ready (DoR):** Liste 2-3 pré-requisitos essenciais que DEVEM ser cumpridos ANTES do início do desenvolvimento (ex: 'Designs de UX aprovados', 'APIs dependentes disponíveis').
    *   **Critérios de Aceitação (ACs):** Liste os critérios testáveis que validam a implementação correta.
    *   **Definition of Done (DoD):** Liste 2-3 critérios que definem quando a story está 100% CONCLUÍDA (ex: 'Código revisado', 'Testes de aceitação passaram', 'Documentação atualizada').

SAÍDA: Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""

USER_PROMPT_V3 = """Analise o contexto JSON abaixo, que contém o Épico-avô e a Feature-pai.

**TAREFA:**
Gere todas as User Stories necessárias para decompor completamente a `ParentFeature`, seguindo todas as suas regras de negócio e formato.

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""

ASSISTANT_PROMPT_V3 = """[
  {
    "title": "Visualização de Histórico de Pedidos",
    "description": "Como um usuário, eu quero visualizar o histórico de pedidos na minha conta, para que eu possa rastrear minhas compras passadas.",
    "priority": "Must Have",
    "definition_of_ready": [
      "API de histórico de pedidos está disponível e documentada.",
      "O design final da página de histórico foi aprovado no Figma."
    ],
    "acceptance_criteria": [
      "Dado que estou logado, quando eu navego para a seção 'Meus Pedidos', então eu devo ver uma lista de todos os meus pedidos passados.",
      "Cada item da lista deve exibir o número do pedido, a data, o valor total e o status.",
      "Eu devo ser capaz de clicar em um pedido para ver seus detalhes completos."
    ],
    "definition_of_done": [
      "Todos os testes automatizados (unitários e de integração) estão passando.",
      "A funcionalidade foi validada em ambiente de staging pelo time de QA."
    ]
  }
]
"""

def update_or_create_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str, language_code: str = "pt"):
    """Atualiza prompts existentes ou cria novos se não existirem."""
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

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
        print("🚀 Iniciando atualização dos prompts de Geração de User Story para V3...")
        
        artifact_type = "user_story"
        new_version = "v3.1" # Version bump para refletir a correção

        update_or_create_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V3, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.USER.value, USER_PROMPT_V3, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V3, new_version)
        
        db.commit()
        print("\n🎉 Todos os prompts de Geração de User Story foram atualizados para a V3 com sucesso!")
        
    except Exception as e:
        print(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
