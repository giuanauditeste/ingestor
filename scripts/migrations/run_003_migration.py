#!/usr/bin/env python3
"""
Executa o script de migração para alterar o tipo da coluna 'version' na tabela prompt_templates.
"""
import sys
import os
from sqlalchemy import text, inspect
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.types import VARCHAR

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.database import engine

def run_migration():
    """Altera o tipo da coluna 'version' para VARCHAR(20)."""
    print("🚀 Alterando o tipo da coluna 'version' para VARCHAR(20) na tabela 'prompt_templates'...")

    sql_script_path = os.path.join(os.path.dirname(__file__), "003_alter_prompt_version_to_string.sql")

    try:
        with open(sql_script_path, 'r', encoding='utf-8') as f:
            sql_command = f.read()

        with engine.connect() as connection:
            # Verificar se a coluna já é do tipo VARCHAR
            inspector = inspect(engine)
            columns = inspector.get_columns('prompt_templates')
            version_column = next((c for c in columns if c['name'] == 'version'), None)

            if version_column and isinstance(version_column['type'], VARCHAR):
                 print("✅ A coluna 'version' já é do tipo VARCHAR. Nenhuma alteração necessária.")
                 return

            connection.execute(text(sql_command))
            connection.commit()
            print("✅ Coluna 'version' alterada com sucesso para VARCHAR(20)!")

    except ProgrammingError as e:
        # Erro comum se a coluna já foi alterada
        if "already exists" in str(e) or "já existe" in str(e):
            print("✅ A coluna 'version' já parece ter sido alterada. Nenhuma ação necessária.")
        else:
            print(f"❌ Erro de programação ao executar migração: {e}")
            sys.exit(1)
    except Exception as e:
        print(f"❌ Erro inesperado ao executar migração: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_migration()
