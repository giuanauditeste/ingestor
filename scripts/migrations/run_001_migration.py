#!/usr/bin/env python3
"""
Executa o script de migração para alterar a tabela epic_consolidation_temp,
trocando a coluna `associated_chunk_id` por `associated_chunk_ids` (JSONB).
"""
import sys
import os
from sqlalchemy import text, inspect
from sqlalchemy.exc import ProgrammingError

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.database import engine

def run_migration():
    """Executa o script SQL para migrar a tabela."""
    print("🚀 Iniciando migração da tabela 'epic_consolidation_temp'...")
    
    # Path para o script SQL
    sql_script_path = os.path.join(os.path.dirname(__file__), "001_alter_temp_epics_to_jsonb.sql")
    
    with engine.connect() as connection:
        inspector = inspect(engine)
        constraint_name = "unique_temp_epic_per_session"

        # 1. Remover a constraint se ela já existir, para tornar o script idempotente
        try:
            # Checar se a constraint existe na tabela
            constraints = inspector.get_unique_constraints('epic_consolidation_temp')
            if any(c['name'] == constraint_name for c in constraints):
                print(f"  - Constraint '{constraint_name}' já existe. Removendo para recriá-la...")
                connection.execute(text(f"ALTER TABLE epic_consolidation_temp DROP CONSTRAINT {constraint_name};"))
                print("  - Constraint removida.")
        except ProgrammingError as e:
            # Ignora o erro se a constraint não existir
            if "does not exist" in str(e):
                print(f"  - Constraint '{constraint_name}' não encontrada, pulando remoção.")
                pass
            else:
                raise

        # 2. Executar o script de migração principal
        try:
            with open(sql_script_path, 'r', encoding='utf-8') as f:
                sql_command = f.read()
            
            connection.execute(text(sql_command))
            connection.commit()
            print("✅ Migração executada com sucesso!")
            print("  - Coluna 'associated_chunk_id' removida.")
            print("  - Coluna 'associated_chunk_ids' (JSONB) adicionada.")
            print(f"  - Constraint '{constraint_name}' criada.")

        except Exception as e:
            print(f"❌ Erro ao executar a migração: {e}")
            connection.rollback()
            sys.exit(1)

if __name__ == "__main__":
    run_migration()
