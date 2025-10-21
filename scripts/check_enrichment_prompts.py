import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate
from app.models import PromptTypeEnum


def get_active_prompt(db: Session, artifact_type: str, prompt_type: str, language_code: str = "pt"):
    """Busca o prompt ativo para um determinado tipo de artefato e tipo de prompt."""
    return db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).first()

def run_check_script():
    """Executa a verificação e exibe os prompts de enriquecimento."""
    db = SessionLocal()
    try:
        print("🔍 VERIFICANDO PROMPTS DE ENRIQUECIMENTO ATUAIS...\n")
        
        artifact_type = "epic_enrichment"
        
        system_prompt = get_active_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value)
        user_prompt = get_active_prompt(db, artifact_type, PromptTypeEnum.USER.value)
        assistant_prompt = get_active_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value)

        if system_prompt:
            print(f"=== SYSTEM PROMPT ===\nVersão: {system_prompt.version}\nConteúdo:\n---\n{system_prompt.content}\n---\n")
        else:
            print(f"❌ Nenhum SYSTEM PROMPT ativo encontrado para '{artifact_type}'.\n")

        if user_prompt:
            print(f"=== USER PROMPT ===\nVersão: {user_prompt.version}\nConteúdo:\n---\n{user_prompt.content}\n---\n")
        else:
            print(f"❌ Nenhum USER PROMPT ativo encontrado para '{artifact_type}'.\n")

        if assistant_prompt:
            print(f"=== ASSISTANT PROMPT ===\nVersão: {assistant_prompt.version}\nConteúdo:\n---\n{assistant_prompt.content}\n---\n")
        else:
            print(f"❌ Nenhum ASSISTANT PROMPT ativo encontrado para '{artifact_type}'.\n")

    except Exception as e:
        print(f"❌ Erro ao verificar prompts: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_check_script()
