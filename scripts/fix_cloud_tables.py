#!/usr/bin/env python3
"""
Script para corrigir as tabelas no banco na nuvem com todas as colunas necessárias.
"""

import os
import sys
from sqlalchemy import create_engine, text

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    sys.exit(1)

def fix_database_tables():
    """Corrige as tabelas no banco na nuvem com todas as colunas necessárias."""
    
    print("🔧 CORRIGINDO TABELAS NO BANCO NA NUVEM")
    print("=" * 60)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # 1. Corrigir tabela requests
            print("📊 Corrigindo tabela requests...")
            
            # Adicionar colunas que estão faltando
            alter_requests = [
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS artifact_type VARCHAR;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS artifact_id INTEGER;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS project_id UUID;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS task_type VARCHAR NOT NULL DEFAULT 'epic';",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS platform VARCHAR(50);",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS created_by VARCHAR;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS use_anonymization BOOLEAN;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS version INTEGER;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS total_prompt_tokens INTEGER DEFAULT 0;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS total_completion_tokens INTEGER DEFAULT 0;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;",
                "ALTER TABLE requests ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_requests:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 2. Corrigir tabela processing_events
            print("\n📊 Corrigindo tabela processing_events...")
            
            alter_processing_events = [
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS request_id VARCHAR NOT NULL;",
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS related_artifact_type VARCHAR(50);",
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS related_artifact_id INTEGER;",
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS event_type VARCHAR(100) NOT NULL;",
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS event_data JSON;",
                "ALTER TABLE processing_events ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_processing_events:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 3. Corrigir tabela document_chunks
            print("\n📊 Corrigindo tabela document_chunks...")
            
            alter_document_chunks = [
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS session_id VARCHAR;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS team_project_id INTEGER;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS project_id UUID;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_index INTEGER;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_text_original TEXT;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_text_anonymized TEXT;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_metadata JSON;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'pending';",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS error_message TEXT;",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();",
                "ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_document_chunks:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 4. Corrigir tabela epics
            print("\n📊 Corrigindo tabela epics...")
            
            alter_epics = [
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS session_id VARCHAR;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS team_project_id INTEGER;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS enrichment_status VARCHAR(50) DEFAULT 'initial_detection';",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS project_id UUID;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS title VARCHAR NOT NULL;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS description TEXT;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS tags JSONB;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true;",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();",
                "ALTER TABLE epics ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_epics:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 5. Corrigir tabela features
            print("\n📊 Corrigindo tabela features...")
            
            alter_features = [
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS parent INTEGER NOT NULL;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS parent_type VARCHAR(50);",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS title VARCHAR NOT NULL;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS project_id UUID;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS description TEXT;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS tags JSONB;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true;",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();",
                "ALTER TABLE features ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_features:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 6. Corrigir tabela user_stories
            print("\n📊 Corrigindo tabela user_stories...")
            
            alter_user_stories = [
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS feature_id INTEGER NOT NULL;",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS title VARCHAR NOT NULL;",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS description TEXT;",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS acceptance_criteria TEXT;",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS tags JSONB;",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();",
                "ALTER TABLE user_stories ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_user_stories:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 7. Corrigir tabela tasks
            print("\n📊 Corrigindo tabela tasks...")
            
            alter_tasks = [
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS user_story_id INTEGER NOT NULL;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS title VARCHAR NOT NULL;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS description TEXT;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS professional_indicated VARCHAR;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS estimate VARCHAR;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS tags JSONB;",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();",
                "ALTER TABLE tasks ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();"
            ]
            
            for sql in alter_tasks:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD COLUMN IF NOT EXISTS')[1].split(';')[0].strip()}: {e}")
            
            conn.commit()
            
            # 8. Adicionar chaves estrangeiras
            print("\n📊 Adicionando chaves estrangeiras...")
            
            foreign_keys = [
                "ALTER TABLE document_chunks ADD CONSTRAINT IF NOT EXISTS fk_document_chunks_session_id FOREIGN KEY (session_id) REFERENCES requests(request_id);",
                "ALTER TABLE epics ADD CONSTRAINT IF NOT EXISTS fk_epics_session_id FOREIGN KEY (session_id) REFERENCES requests(request_id);",
                "ALTER TABLE features ADD CONSTRAINT IF NOT EXISTS fk_features_parent FOREIGN KEY (parent) REFERENCES epics(id);",
                "ALTER TABLE user_stories ADD CONSTRAINT IF NOT EXISTS fk_user_stories_feature_id FOREIGN KEY (feature_id) REFERENCES features(id);",
                "ALTER TABLE tasks ADD CONSTRAINT IF NOT EXISTS fk_tasks_user_story_id FOREIGN KEY (user_story_id) REFERENCES user_stories(id);",
                "ALTER TABLE processing_events ADD CONSTRAINT IF NOT EXISTS fk_processing_events_request_id FOREIGN KEY (request_id) REFERENCES requests(request_id);"
            ]
            
            for sql in foreign_keys:
                try:
                    conn.execute(text(sql))
                    print(f"   ✅ {sql.split('ADD CONSTRAINT IF NOT EXISTS')[1].split(' FOREIGN KEY')[0].strip()}")
                except Exception as e:
                    print(f"   ⚠️ {sql.split('ADD CONSTRAINT IF NOT EXISTS')[1].split(' FOREIGN KEY')[0].strip()}: {e}")
            
            conn.commit()
            
            print("\n✅ CORREÇÃO DAS TABELAS CONCLUÍDA!")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao corrigir tabelas: {e}")
        return False

if __name__ == "__main__":
    success = fix_database_tables()
    if success:
        print("\n🎉 TABELAS CORRIGIDAS COM SUCESSO!")
        print("✅ Banco na nuvem pronto para uso")
    else:
        print("\n❌ FALHA NA CORREÇÃO DAS TABELAS")
    
    sys.exit(0 if success else 1)
