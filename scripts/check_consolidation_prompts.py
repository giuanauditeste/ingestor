#!/usr/bin/env python3
"""
Script para verificar os prompts de consolidação atuais
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

def check_consolidation_prompts():
    db = SessionLocal()
    try:
        print("🔍 VERIFICANDO PROMPTS DE CONSOLIDAÇÃO ATUAIS...")
        
        # System prompt
        system_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_consolidation',
            PromptTemplate.prompt_type == PromptTypeEnum.SYSTEM.value,
            PromptTemplate.is_active == True
        ).first()
        
        print(f"\n=== SYSTEM PROMPT ===")
        if system_prompt:
            print(f"Versão: {system_prompt.version}")
            print(f"Conteúdo: {system_prompt.content[:200]}...")
        else:
            print("❌ Não encontrado")
        
        # User prompt
        user_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_consolidation',
            PromptTemplate.prompt_type == PromptTypeEnum.USER.value,
            PromptTemplate.is_active == True
        ).first()
        
        print(f"\n=== USER PROMPT ===")
        if user_prompt:
            print(f"Versão: {user_prompt.version}")
            print(f"Conteúdo: {user_prompt.content[:200]}...")
        else:
            print("❌ Não encontrado")
            
        # Assistant prompt
        assistant_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_consolidation',
            PromptTemplate.prompt_type == PromptTypeEnum.ASSISTANT.value,
            PromptTemplate.is_active == True
        ).first()
        
        print(f"\n=== ASSISTANT PROMPT ===")
        if assistant_prompt:
            print(f"Versão: {assistant_prompt.version}")
            print(f"Conteúdo: {assistant_prompt.content[:200]}...")
        else:
            print("❌ Não encontrado")
            
    except Exception as e:
        print(f"❌ Erro: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_consolidation_prompts()
