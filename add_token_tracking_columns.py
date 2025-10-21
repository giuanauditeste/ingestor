#!/usr/bin/env python3
"""
Script para adicionar colunas de controle de tokens na tabela preprocessing_requests.
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# Configurações do banco
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:adm1234@host.docker.internal:5432/postgres")

def add_token_tracking_columns():
    """Adiciona colunas de controle de tokens se não existirem."""
    try:
        # Conectar ao banco
        conn = psycopg2.connect(DATABASE_URL)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        print("🔍 Verificando se as colunas de tokens já existem...")
        
        # Verificar se as colunas já existem
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'preprocessing_requests' 
            AND column_name IN ('total_prompt_tokens', 'total_completion_tokens')
        """)
        
        existing_columns = [row[0] for row in cursor.fetchall()]
        
        columns_to_add = []
        if 'total_prompt_tokens' not in existing_columns:
            columns_to_add.append('total_prompt_tokens')
        if 'total_completion_tokens' not in existing_columns:
            columns_to_add.append('total_completion_tokens')
        
        if not columns_to_add:
            print("✅ Todas as colunas de tokens já existem!")
            return
        
        print(f"📝 Adicionando colunas: {columns_to_add}")
        
        # Adicionar colunas que não existem
        for column in columns_to_add:
            cursor.execute(f"""
                ALTER TABLE preprocessing_requests 
                ADD COLUMN {column} INTEGER DEFAULT 0
            """)
            print(f"✅ Coluna '{column}' adicionada com sucesso!")
        
        print("🎉 Migração concluída com sucesso!")
        
    except Exception as e:
        print(f"❌ Erro durante a migração: {e}")
        raise
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    add_token_tracking_columns()
