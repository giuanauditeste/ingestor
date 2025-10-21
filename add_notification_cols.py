#!/usr/bin/env python3
"""
Script de migração para adicionar colunas de notificação à tabela preprocessing_requests.
"""
import sys
import os
import logging
from sqlalchemy import text, inspect, Column, String, Integer

# Adicionar a raiz do projeto ao sys.path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("DB_MIGRATION_ADD_NOTIFICATION_COLS")

try:
    from app.database import engine
    logger.info("Módulos e conexão com o banco de dados importados com sucesso.")
except ImportError as e:
    logger.error(f"Falha ao importar módulos: {e}")
    sys.exit(1)

def add_notification_columns():
    """Adiciona as colunas 'platform', 'work_item_id', 'parent_board_id', 'version' à tabela 'preprocessing_requests' se não existirem."""
    
    table_name = "preprocessing_requests"
    columns_to_add = {
        "platform": Column(String(50), nullable=True),
        "work_item_id": Column(String, nullable=True),
        "parent_board_id": Column(String, nullable=True),
        "version": Column(Integer, nullable=True)
    }

    with engine.connect() as connection:
        try:
            inspector = inspect(engine)
            existing_columns = [col['name'] for col in inspector.get_columns(table_name)]
            
            logger.info(f"Colunas existentes em '{table_name}': {existing_columns}")

            for col_name, col_obj in columns_to_add.items():
                if col_name not in existing_columns:
                    logger.info(f"Coluna '{col_name}' não encontrada. Adicionando...")
                    col_type = col_obj.type.compile(engine.dialect)
                    connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN "{col_name}" {col_type}'))
                    logger.info(f"✅ Coluna '{col_name}' adicionada com sucesso.")
                else:
                    logger.info(f"☑️ Coluna '{col_name}' já existe. Nenhuma ação necessária.")
            
            # Finaliza a transação
            connection.commit()
            logger.info("Migração concluída com sucesso.")
            
        except Exception as e:
            logger.error(f"❌ Falha durante a migração: {e}", exc_info=True)
            connection.rollback()
            raise

if __name__ == "__main__":
    try:
        add_notification_columns()
    except Exception as e:
        logger.error("A execução do script de migração falhou.")
        sys.exit(1)
