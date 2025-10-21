#!/usr/bin/env python3
import sys
import os
sys.path.append('.')

from app.database import SessionLocal
from app.models import PromptTemplate
from sqlalchemy import desc

def read_current_prompts():
    db = SessionLocal()
    try:
        # Buscar prompts de detecção mais recentes
        system_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_detection_from_chunk',
            PromptTemplate.prompt_type == 'system',
            PromptTemplate.is_active == True
        ).order_by(desc(PromptTemplate.id)).first()
        
        user_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_detection_from_chunk',
            PromptTemplate.prompt_type == 'user',
            PromptTemplate.is_active == True
        ).order_by(desc(PromptTemplate.id)).first()
        
        print("=== PROMPT SYSTEM ATUAL ===")
        if system_prompt:
            print(system_prompt.content)
        else:
            print("Não encontrado")
            
        print("\n=== PROMPT USER ATUAL ===")
        if user_prompt:
            print(user_prompt.content)
        else:
            print("Não encontrado")
            
    except Exception as e:
        print(f"Erro: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    read_current_prompts()
