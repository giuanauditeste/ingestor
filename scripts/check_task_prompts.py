#!/usr/bin/env python3
"""
Script para verificar os prompts atuais de geração de Tasks no banco de dados.
"""
import sys
import os
from sqlalchemy.orm import Session

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

def check_task_prompts():
    """Verifica os prompts atuais para geração de Tasks."""
    db = SessionLocal()
    try:
        print("🔍 Verificando prompts atuais para geração de Tasks...")
        print("=" * 60)
        
        # Buscar prompts ativos para 'task'
        prompts = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == "task",
            PromptTemplate.is_active == True
        ).all()
        
        if not prompts:
            print("❌ Nenhum prompt ativo encontrado para 'task'.")
            print("📝 Será necessário criar os prompts V1 para Tasks.")
            return
        
        print(f"✅ Encontrados {len(prompts)} prompts ativos para 'task':")
        print()
        
        for prompt in prompts:
            print(f"📋 {prompt.prompt_type.upper()} (v{prompt.version})")
            print(f"   Idioma: {prompt.language_code}")
            print(f"   Criado em: {prompt.created_at}")
            print(f"   Conteúdo (primeiros 200 chars):")
            print(f"   {prompt.content[:200]}...")
            print("-" * 40)
        
        # Verificar se temos todos os tipos necessários
        prompt_types = {p.prompt_type for p in prompts}
        required_types = {"system", "user", "assistant"}
        missing_types = required_types - prompt_types
        
        if missing_types:
            print(f"⚠️  Tipos de prompt faltando: {missing_types}")
        else:
            print("✅ Todos os tipos de prompt necessários estão presentes.")
            
    except Exception as e:
        print(f"❌ Erro ao verificar prompts: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_task_prompts()
