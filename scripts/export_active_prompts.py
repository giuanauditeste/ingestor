#!/usr/bin/env python3
"""
Script para exportar todos os prompts ativos do banco de dados atual
e gerar um script SQL para inserção no novo schema.
"""

import os
import sys
import json
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.models import PromptTemplate
from app.core.config import settings

def get_database_connection():
    """Cria conexão com o banco de dados atual"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocal()

def export_active_prompts():
    """Exporta todos os prompts ativos do banco atual"""
    db = get_database_connection()
    
    try:
        # Buscar todos os prompts ativos
        prompts = db.query(PromptTemplate).filter(
            PromptTemplate.is_active == True
        ).order_by(
            PromptTemplate.artifact_type,
            PromptTemplate.prompt_type,
            PromptTemplate.language_code,
            PromptTemplate.version.desc()
        ).all()
        
        print(f"Encontrados {len(prompts)} prompts ativos")
        
        # Organizar por tipo de artefato
        prompts_by_artifact = {}
        for prompt in prompts:
            artifact_type = prompt.artifact_type
            if artifact_type not in prompts_by_artifact:
                prompts_by_artifact[artifact_type] = {}
            
            prompt_key = f"{prompt.prompt_type}_{prompt.language_code}"
            if prompt_key not in prompts_by_artifact[artifact_type]:
                prompts_by_artifact[artifact_type][prompt_key] = prompt
        
        # Gerar script SQL
        generate_sql_script(prompts_by_artifact)
        
        # Gerar arquivo JSON para referência
        generate_json_export(prompts_by_artifact)
        
    except Exception as e:
        print(f"Erro ao exportar prompts: {e}")
        raise
    finally:
        db.close()

def generate_sql_script(prompts_by_artifact):
    """Gera script SQL para inserção dos prompts"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"scripts/insert_prompts_{timestamp}.sql"
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write("-- Script de inserção de prompts ativos\n")
        f.write(f"-- Gerado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("-- Schema: ingestor_api\n\n")
        
        f.write("-- Criar schema se não existir\n")
        f.write("CREATE SCHEMA IF NOT EXISTS ingestor_api;\n\n")
        
        f.write("-- Usar o schema\n")
        f.write("SET search_path TO ingestor_api;\n\n")
        
        f.write("-- Inserir prompts\n")
        f.write("INSERT INTO prompt_templates (artifact_type, prompt_type, content, version, is_active, language_code, created_at, updated_at) VALUES\n")
        
        values = []
        for artifact_type, prompts in prompts_by_artifact.items():
            for prompt_key, prompt in prompts.items():
                # Escapar aspas simples no conteúdo
                content_escaped = prompt.content.replace("'", "''")
                
                values.append(f"('{prompt.artifact_type}', '{prompt.prompt_type}', '{content_escaped}', '{prompt.version}', {prompt.is_active}, '{prompt.language_code}', NOW(), NOW())")
        
        f.write(",\n".join(values))
        f.write(";\n\n")
        
        f.write("-- Verificar inserção\n")
        f.write("SELECT artifact_type, prompt_type, language_code, COUNT(*) as count FROM prompt_templates GROUP BY artifact_type, prompt_type, language_code ORDER BY artifact_type, prompt_type, language_code;\n")
    
    print(f"Script SQL gerado: {filename}")

def generate_json_export(prompts_by_artifact):
    """Gera arquivo JSON com os prompts para referência"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"scripts/prompts_export_{timestamp}.json"
    
    export_data = {
        "exported_at": datetime.now().isoformat(),
        "total_prompts": sum(len(prompts) for prompts in prompts_by_artifact.values()),
        "prompts_by_artifact": {}
    }
    
    for artifact_type, prompts in prompts_by_artifact.items():
        export_data["prompts_by_artifact"][artifact_type] = {}
        for prompt_key, prompt in prompts.items():
            export_data["prompts_by_artifact"][artifact_type][prompt_key] = {
                "id": prompt.id,
                "artifact_type": prompt.artifact_type,
                "prompt_type": prompt.prompt_type,
                "content": prompt.content,
                "version": prompt.version,
                "is_active": prompt.is_active,
                "language_code": prompt.language_code,
                "created_at": prompt.created_at.isoformat() if prompt.created_at else None,
                "updated_at": prompt.updated_at.isoformat() if prompt.updated_at else None
            }
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
    
    print(f"Arquivo JSON gerado: {filename}")

def print_summary(prompts_by_artifact):
    """Imprime resumo dos prompts encontrados"""
    print("\n" + "="*60)
    print("RESUMO DOS PROMPTS ATIVOS")
    print("="*60)
    
    for artifact_type, prompts in prompts_by_artifact.items():
        print(f"\n📋 {artifact_type.upper()}:")
        for prompt_key, prompt in prompts.items():
            print(f"  • {prompt.prompt_type} ({prompt.language_code}) - v{prompt.version}")
    
    print(f"\nTotal: {sum(len(prompts) for prompts in prompts_by_artifact.values())} prompts ativos")

if __name__ == "__main__":
    print("🚀 Exportando prompts ativos do banco de dados...")
    export_active_prompts()
    print("✅ Exportação concluída!")
