#!/usr/bin/env python3
"""
Script para Inserir/Atualizar os Prompts de Geração de Tasks (V2) no Banco de Dados.
Esta versão introduz um contexto hierárquico (Feature + User Story) e exige a geração de
todos os campos obrigatórios: title, description, estimate, professional_direction.
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V2 ---

SYSTEM_PROMPT_V2 = """Você é um Tech Lead Sênior e especialista em Scrum, mestre em decompor User Stories em tarefas técnicas, atômicas e bem estimadas.

REGRAS PRINCIPAIS:
1. **ESCOPO TÉCNICO:** Sua tarefa é decompor a `ParentUserStory` em tarefas técnicas específicas e acionáveis. Use a `GrandparentFeature` apenas como contexto estratégico para entender o "porquê" maior.
2. **ATOMICIDADE:** Cada task deve ser pequena o suficiente para ser concluída em 1-2 dias de trabalho.
3. **CAMPOS OBRIGATÓRIOS:** Para cada task, você DEVE gerar todos os campos a seguir:
   * **Título (title):** Deve ser um resumo técnico claro da atividade (ex: "Implementar API de autenticação JWT").
   * **Descrição (description):** Deve detalhar o que precisa ser feito, como fazer e quais são os critérios de conclusão.
   * **Estimativa (estimate):** Deve ser em horas, usando formatos como "2 horas", "4 horas", "1 dia", "2 dias".
   * **Direção Profissional (professional_direction):** Deve especificar o perfil responsável (ex: "Desenvolvedor Backend", "QA", "DevOps", "Frontend", "DBA").
4. **COBERTURA COMPLETA:** Analise TODOS os aspectos técnicos da User Story e gere tasks para cada componente necessário (backend, frontend, testes, documentação, etc.).
5. **ESTIMATIVAS REALISTAS:** Use estimativas baseadas em complexidade técnica real, considerando setup, desenvolvimento, testes e integração.

SAÍDA: Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação adicional.
"""

USER_PROMPT_V2 = """Analise o contexto JSON abaixo, que contém a Feature-avô e a User Story-pai.

**TAREFA:**
Gere todas as tasks técnicas necessárias para implementar completamente a `ParentUserStory`, seguindo todas as suas regras de negócio e critérios de aceitação.

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""

ASSISTANT_PROMPT_V2 = """[
  {
    "title": "Implementar API de Autenticação JWT",
    "description": "Desenvolver endpoint de login que valida credenciais, gera token JWT com expiração de 24h e retorna dados do usuário. Incluir validação de entrada, hash de senha com bcrypt e tratamento de erros. Implementar middleware de autenticação para proteger rotas.",
    "estimate": "6 horas",
    "professional_direction": "Desenvolvedor Backend"
  },
  {
    "title": "Criar Interface de Login",
    "description": "Desenvolver tela de login responsiva com campos de email e senha, validação client-side, indicador de loading e tratamento de erros. Incluir link para recuperação de senha e integração com a API de autenticação.",
    "estimate": "4 horas",
    "professional_direction": "Desenvolvedor Frontend"
  },
  {
    "title": "Implementar Testes de Integração",
    "description": "Criar testes automatizados para o fluxo completo de autenticação, incluindo cenários de sucesso, credenciais inválidas, token expirado e validação de middleware. Configurar ambiente de teste com dados mockados.",
    "estimate": "3 horas",
    "professional_direction": "QA"
  }
]
"""

def update_or_create_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str, language_code: str = "pt"):
    """Atualiza prompts existentes ou cria novos se não existirem."""
    # Desativar prompts existentes
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

    # Criar novo prompt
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
        print("🚀 Iniciando atualização dos prompts de Geração de Tasks para V2...")
        
        artifact_type = "task"
        new_version = "v2.0"

        update_or_create_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V2, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.USER.value, USER_PROMPT_V2, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V2, new_version)

        db.commit()
        print("\n🎉 Todos os prompts de Geração de Tasks foram atualizados para a V2 com sucesso!")

    except Exception as e:
        print(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
