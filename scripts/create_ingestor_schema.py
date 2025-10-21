#!/usr/bin/env python3
"""
Script de migração para criar o novo schema 'ingestor_api' com todas as tabelas necessárias.
Este script cria um schema isolado para não interferir com o banco de produção atual.
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text, MetaData
from sqlalchemy.orm import sessionmaker
from app.models import Base
from app.core.config import settings

def get_database_connection():
    """Cria conexão com o banco de dados"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, SessionLocal()

def create_schema_and_tables():
    """Cria o novo schema e todas as tabelas"""
    engine, SessionLocal = get_database_connection()
    
    try:
        with engine.connect() as conn:
            # Criar schema se não existir
            print("📁 Criando schema 'ingestor_api'...")
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS ingestor_api;"))
            conn.commit()
            
            # Definir o schema padrão para esta sessão
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            
            # Criar todas as tabelas usando os modelos SQLAlchemy
            print("🏗️  Criando tabelas no schema 'ingestor_api'...")
            
            # Criar tabelas uma por uma para melhor controle
            tables_to_create = [
                "prompt_templates",
                "requests", 
                "document_chunks",
                "epics",
                "artifact_chunks",
                "epic_consolidation_temp",
                "processing_events",
                "features",
                "user_stories", 
                "tasks",
                "bugs",
                "issues",
                "pbis",
                "test_cases",
                "actions",
                "wbs"
            ]
            
            for table_name in tables_to_create:
                try:
                    # Usar o modelo correspondente para criar a tabela
                    model_class = get_model_class(table_name)
                    if model_class:
                        model_class.__table__.create(conn, checkfirst=True)
                        print(f"  ✅ {table_name}")
                    else:
                        print(f"  ❌ Modelo não encontrado para {table_name}")
                except Exception as e:
                    print(f"  ❌ Erro ao criar {table_name}: {e}")
            
            # Criar índices adicionais para performance
            print("🔍 Criando índices adicionais...")
            create_additional_indexes(conn)
            
            # Verificar tabelas criadas
            print("\n📊 Verificando tabelas criadas...")
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api' 
                ORDER BY table_name;
            """))
            
            tables = [row[0] for row in result]
            print(f"Tabelas criadas: {len(tables)}")
            for table in tables:
                print(f"  • {table}")
            
            conn.commit()
            print("\n✅ Schema e tabelas criados com sucesso!")
            
    except Exception as e:
        print(f"❌ Erro durante a criação do schema: {e}")
        raise
    finally:
        engine.dispose()

def get_model_class(table_name):
    """Retorna a classe do modelo SQLAlchemy para uma tabela"""
    model_mapping = {
        "prompt_templates": "PromptTemplate",
        "requests": "Request",
        "document_chunks": "DocumentChunk", 
        "epics": "Epic",
        "artifact_chunks": "ArtifactChunk",
        "epic_consolidation_temp": "EpicConsolidationTemp",
        "processing_events": "ProcessingEvent",
        "features": "Feature",
        "user_stories": "UserStory",
        "tasks": "Task", 
        "bugs": "Bug",
        "issues": "Issue",
        "pbis": "PBI",
        "test_cases": "TestCase",
        "actions": "Action",
        "wbs": "WBS"
    }
    
    class_name = model_mapping.get(table_name)
    if class_name:
        return getattr(sys.modules['app.models'], class_name)
    return None

def create_additional_indexes(conn):
    """Cria índices adicionais para melhorar performance"""
    indexes = [
        # Índices para requests
        "CREATE INDEX IF NOT EXISTS idx_requests_project_id ON requests(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_requests_team_project_id ON requests(team_project_id);",
        "CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);",
        "CREATE INDEX IF NOT EXISTS idx_requests_task_type ON requests(task_type);",
        
        # Índices para epics
        "CREATE INDEX IF NOT EXISTS idx_epics_project_id ON epics(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_epics_team_project_id ON epics(team_project_id);",
        "CREATE INDEX IF NOT EXISTS idx_epics_session_id ON epics(session_id);",
        
        # Índices para features
        "CREATE INDEX IF NOT EXISTS idx_features_project_id ON features(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_features_parent ON features(parent);",
        
        # Índices para user_stories
        "CREATE INDEX IF NOT EXISTS idx_user_stories_project_id ON user_stories(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_user_stories_parent ON user_stories(parent);",
        
        # Índices para tasks
        "CREATE INDEX IF NOT EXISTS idx_tasks_project_id ON tasks(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_tasks_parent ON tasks(parent);",
        
        # Índices para document_chunks
        "CREATE INDEX IF NOT EXISTS idx_document_chunks_project_id ON document_chunks(project_id);",
        "CREATE INDEX IF NOT EXISTS idx_document_chunks_team_project_id ON document_chunks(team_project_id);",
        "CREATE INDEX IF NOT EXISTS idx_document_chunks_status ON document_chunks(status);",
    ]
    
    for index_sql in indexes:
        try:
            conn.execute(text(index_sql))
            conn.commit()  # Commit após cada índice
            print(f"  ✅ Índice criado")
        except Exception as e:
            print(f"  ⚠️  Aviso ao criar índice: {e}")
            conn.rollback()  # Rollback em caso de erro

def verify_schema():
    """Verifica se o schema foi criado corretamente"""
    engine, SessionLocal = get_database_connection()
    
    try:
        with engine.connect() as conn:
            # Verificar se o schema existe
            result = conn.execute(text("""
                SELECT schema_name 
                FROM information_schema.schemata 
                WHERE schema_name = 'ingestor_api';
            """))
            
            if result.fetchone():
                print("✅ Schema 'ingestor_api' existe")
            else:
                print("❌ Schema 'ingestor_api' não encontrado")
                return False
            
            # Verificar tabelas
            result = conn.execute(text("""
                SELECT COUNT(*) as table_count
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api';
            """))
            
            table_count = result.fetchone()[0]
            print(f"✅ {table_count} tabelas encontradas no schema")
            
            return table_count > 0
            
    except Exception as e:
        print(f"❌ Erro na verificação: {e}")
        return False
    finally:
        engine.dispose()

def main():
    """Função principal"""
    print("🚀 Iniciando migração para o novo schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🔗 Database URL: {settings.DATABASE_URL[:20]}...")
    
    try:
        # Criar schema e tabelas
        create_schema_and_tables()
        
        # Verificar se foi criado corretamente
        if verify_schema():
            print("\n🎉 Migração concluída com sucesso!")
            print("\n📋 Próximos passos:")
            print("1. Execute o script de inserção de prompts")
            print("2. Teste a conexão com o novo schema")
            print("3. Configure a aplicação para usar o schema 'ingestor_api'")
        else:
            print("\n❌ Falha na verificação do schema")
            
    except Exception as e:
        print(f"\n❌ Erro durante a migração: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
