#!/usr/bin/env python3
"""
Script para analisar prompts de épicos e executar testes de qualidade
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, Epic
from sqlalchemy.orm import Session
import json

def analyze_epic_prompts():
    """Analisa todos os prompts relacionados a épicos."""
    with SessionLocal() as db:
        print("=== ANÁLISE DE PROMPTS DE ÉPICOS ===\n")
        
        # Listar todos os tipos de artefatos
        artifact_types = db.query(PromptTemplate.artifact_type).distinct().all()
        print("📋 TIPOS DE ARTEFATOS DISPONÍVEIS:")
        for at in artifact_types:
            print(f"  - {at[0]}")
        
        print("\n" + "="*60)
        
        # Buscar prompts de épicos
        epic_prompts = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type.like('%epic%')
        ).all()
        
        if not epic_prompts:
            print("❌ Nenhum prompt de épico encontrado!")
            return
        
        print(f"\n🎯 PROMPTS DE ÉPICOS ENCONTRADOS ({len(epic_prompts)}):")
        
        for prompt in epic_prompts:
            print(f"\n--- {prompt.artifact_type.upper()} - {prompt.prompt_type.upper()} ---")
            print(f"📊 Ativo: {'✅' if prompt.is_active else '❌'}")
            print(f"🌐 Idioma: {prompt.language_code}")
            print(f"📝 Versão: {prompt.version}")
            print(f"📄 Conteúdo ({len(prompt.content)} chars):")
            print("-" * 40)
            print(prompt.content)
            print("-" * 40)

def analyze_epic_quality():
    """Analisa qualidade dos épicos existentes."""
    with SessionLocal() as db:
        print("\n=== ANÁLISE DE QUALIDADE DOS ÉPICOS ===\n")
        
        # Buscar épicos recentes
        recent_epics = db.query(Epic).order_by(Epic.created_at.desc()).limit(5).all()
        
        if not recent_epics:
            print("❌ Nenhum épico encontrado no banco de dados!")
            return
        
        print(f"📊 ÉPICOS RECENTES ({len(recent_epics)}):")
        
        for i, epic in enumerate(recent_epics, 1):
            print(f"\n--- ÉPICO {i} (ID: {epic.id}) ---")
            print(f"📝 Título: {epic.title}")
            print(f"📄 Descrição: {epic.description[:200]}..." if epic.description else "Sem descrição")
            print(f"🏷️ Tags: {', '.join(epic.tags) if epic.tags else 'Nenhuma'}")
            print(f"📊 Status Enriquecimento: {epic.enrichment_status}")
            print(f"🔢 Versão: {epic.version}")
            print(f"📅 Criado: {epic.created_at}")
            print(f"🔄 Atualizado: {epic.updated_at}")

if __name__ == "__main__":
    analyze_epic_prompts()
    analyze_epic_quality()
