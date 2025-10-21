#!/usr/bin/env python3
"""
Executa o script de migração para adicionar campos de auditoria à tabela epic_consolidation_temp.
"""
import sys
import os
from sqlalchemy import text

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.database import engine

def run_migration():
    """Executa o script SQL para adicionar campos de auditoria."""
    print("🚀 Adicionando campos de auditoria à tabela 'epic_consolidation_temp'...")
    
    # Path para o script SQL
    sql_script_path = os.path.join(os.path.dirname(__file__), "002_add_audit_fields_to_temp_epics.sql")
    
    try:
        with open(sql_script_path, 'r', encoding='utf-8') as f:
            sql_command = f.read()
        
        with engine.connect() as connection:
            connection.execute(text(sql_command))
            connection.commit()
        print("✅ Campos de auditoria adicionados com sucesso!")
        print("  - Campo 'processed_at' adicionado.")
        print("  - Campo 'final_epic_id' adicionado.")
        print("  - Índices criados para performance.")
    except Exception as e:
        print(f"❌ Erro ao executar a migração: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_migration()
