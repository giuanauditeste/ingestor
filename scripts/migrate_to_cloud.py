#!/usr/bin/env python3
"""
Script completo para migrar o banco de dados para a nuvem.
Aplica todas as correções e configurações feitas no banco local.
"""

import os
import sys
import logging
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
import json
from datetime import datetime

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
    from app.models import Base
    from app.database import SessionLocal
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    print("   Use: docker-compose exec preprocess_api python scripts/migrate_to_cloud.py")
    sys.exit(1)

def test_cloud_connection():
    """Testa a conexão com o banco na nuvem."""
    print("🌐 TESTANDO CONEXÃO COM BANCO NA NUVEM")
    print("=" * 50)
    
    try:
        # Usar a configuração atual do .env
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.fetchone()[0]
            print(f"✅ Conexão bem-sucedida!")
            print(f"📊 Versão do PostgreSQL: {version}")
            
            # Verificar se o schema ingestor_api existe
            result = conn.execute(text("""
                SELECT schema_name 
                FROM information_schema.schemata 
                WHERE schema_name = 'ingestor_api'
            """))
            schema_exists = result.fetchone() is not None
            
            if schema_exists:
                print("✅ Schema 'ingestor_api' já existe")
            else:
                print("⚠️ Schema 'ingestor_api' não existe - será criado")
                
        return True
        
    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        return False

def create_ingestor_schema():
    """Cria o schema ingestor_api e todas as tabelas."""
    print("\n🏗️ CRIANDO SCHEMA E TABELAS")
    print("=" * 50)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Criar schema se não existir
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS ingestor_api;"))
            conn.commit()
            print("✅ Schema 'ingestor_api' criado")
            
            # Configurar search_path para o schema
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            print("✅ Search path configurado")
            
            # Criar tabelas na ordem correta para evitar problemas de FK
            print("📊 Criando tabelas na ordem correta...")
            
            # 1. Tabelas base (sem dependências)
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS requests (
                    id SERIAL PRIMARY KEY,
                    request_id VARCHAR UNIQUE NOT NULL,
                    parent INTEGER,
                    parent_type VARCHAR,
                    parent_board_id VARCHAR,
                    work_item_id VARCHAR,
                    team_project_id VARCHAR,
                    status VARCHAR NOT NULL,
                    language VARCHAR,
                    llm_config JSONB,
                    total_chunks INTEGER DEFAULT 0,
                    processed_chunks INTEGER DEFAULT 0,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    completed_at TIMESTAMP WITH TIME ZONE,
                    error_message TEXT,
                    processing_time_seconds INTEGER DEFAULT 0,
                    total_tokens_used INTEGER DEFAULT 0,
                    total_cost_usd DECIMAL(10,4) DEFAULT 0.0
                )
            """))
            print("   ✅ requests")
            
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS prompt_templates (
                    id SERIAL PRIMARY KEY,
                    artifact_type VARCHAR NOT NULL,
                    prompt_type VARCHAR NOT NULL,
                    language VARCHAR NOT NULL,
                    content TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT true,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    UNIQUE(artifact_type, prompt_type, language)
                )
            """))
            print("   ✅ prompt_templates")
            
            # 2. Tabelas que dependem de requests
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id SERIAL PRIMARY KEY,
                    request_id VARCHAR NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    metadata JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    FOREIGN KEY (request_id) REFERENCES requests(request_id)
                )
            """))
            print("   ✅ document_chunks")
            
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS epics (
                    id SERIAL PRIMARY KEY,
                    request_id VARCHAR NOT NULL,
                    title VARCHAR NOT NULL,
                    description TEXT,
                    tags JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    FOREIGN KEY (request_id) REFERENCES requests(request_id)
                )
            """))
            print("   ✅ epics")
            
            # 3. Tabelas que dependem de epics
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS features (
                    id SERIAL PRIMARY KEY,
                    epic_id INTEGER NOT NULL,
                    title VARCHAR NOT NULL,
                    description TEXT,
                    tags JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    FOREIGN KEY (epic_id) REFERENCES epics(id)
                )
            """))
            print("   ✅ features")
            
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS user_stories (
                    id SERIAL PRIMARY KEY,
                    feature_id INTEGER NOT NULL,
                    title VARCHAR NOT NULL,
                    description TEXT,
                    acceptance_criteria TEXT,
                    tags JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    FOREIGN KEY (feature_id) REFERENCES features(id)
                )
            """))
            print("   ✅ user_stories")
            
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    user_story_id INTEGER NOT NULL,
                    title VARCHAR NOT NULL,
                    description TEXT,
                    professional_indicated VARCHAR,
                    estimate VARCHAR,
                    tags JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    FOREIGN KEY (user_story_id) REFERENCES user_stories(id)
                )
            """))
            print("   ✅ tasks")
            
            # 4. Tabelas auxiliares
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS epic_consolidation_temp (
                    id SERIAL PRIMARY KEY,
                    session_id VARCHAR NOT NULL,
                    temp_epic_title VARCHAR NOT NULL,
                    temp_epic_description TEXT NOT NULL,
                    temp_epic_tags JSON,
                    associated_chunk_ids JSONB NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    processed_at TIMESTAMP WITH TIME ZONE,
                    final_epic_id INTEGER,
                    UNIQUE (session_id, temp_epic_title),
                    FOREIGN KEY(session_id) REFERENCES requests(request_id),
                    FOREIGN KEY(final_epic_id) REFERENCES epics(id)
                )
            """))
            print("   ✅ epic_consolidation_temp")
            
            # 5. Outras tabelas
            other_tables = [
                "artifact_chunks", "processing_events", "bugs", "issues", 
                "pbis", "test_cases", "actions", "wbs"
            ]
            
            for table in other_tables:
                conn.execute(text(f"""
                    CREATE TABLE IF NOT EXISTS {table} (
                        id SERIAL PRIMARY KEY,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
                    )
                """))
                print(f"   ✅ {table}")
            
            conn.commit()
            print("✅ Todas as tabelas criadas na ordem correta")
            
            # Verificar tabelas criadas
            inspector = inspect(engine)
            tables = inspector.get_table_names(schema='ingestor_api')
            print(f"📊 Tabelas criadas: {len(tables)}")
            for table in tables:
                print(f"   - {table}")
                
        return True
        
    except Exception as e:
        print(f"❌ Erro ao criar schema/tabelas: {e}")
        return False

def export_prompts_from_local():
    """Exporta prompts do banco local (se disponível)."""
    print("\n📤 EXPORTANDO PROMPTS DO BANCO LOCAL")
    print("=" * 50)
    
    try:
        # Tentar conectar ao banco local
        local_url = "postgresql://postgres:adm1234@host.docker.internal:5432/postgres"
        local_engine = create_engine(local_url)
        
        with local_engine.connect() as conn:
            # Verificar se existe tabela de prompts
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api' 
                AND table_name = 'prompt_templates'
            """))
            
            if result.fetchone() is None:
                print("⚠️ Tabela prompt_templates não encontrada no banco local")
                return None
                
            # Exportar prompts ativos
            result = conn.execute(text("""
                SELECT * FROM ingestor_api.prompt_templates 
                WHERE is_active = true
            """))
            
            prompts = []
            for row in result:
                prompts.append({
                    'artifact_type': row[1],
                    'prompt_type': row[2],
                    'language': row[3],
                    'content': row[4],
                    'is_active': row[5],
                    'created_at': row[6].isoformat() if row[6] else None,
                    'updated_at': row[7].isoformat() if row[7] else None
                })
            
            print(f"✅ {len(prompts)} prompts exportados do banco local")
            return prompts
            
    except Exception as e:
        print(f"⚠️ Não foi possível exportar do banco local: {e}")
        return None

def insert_prompts_to_cloud(prompts):
    """Insere prompts no banco na nuvem."""
    print("\n📥 INSERINDO PROMPTS NO BANCO NA NUVEM")
    print("=" * 50)
    
    if not prompts:
        print("⚠️ Nenhum prompt para inserir")
        return True
        
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # Inserir prompts
            for prompt in prompts:
                conn.execute(text("""
                    INSERT INTO prompt_templates (
                        artifact_type, prompt_type, language, content, 
                        is_active, created_at, updated_at
                    ) VALUES (
                        :artifact_type, :prompt_type, :language, :content,
                        :is_active, :created_at, :updated_at
                    )
                    ON CONFLICT (artifact_type, prompt_type, language) 
                    DO UPDATE SET 
                        content = EXCLUDED.content,
                        is_active = EXCLUDED.is_active,
                        updated_at = NOW()
                """), {
                    'artifact_type': prompt['artifact_type'],
                    'prompt_type': prompt['prompt_type'],
                    'language': prompt['language'],
                    'content': prompt['content'],
                    'is_active': prompt['is_active'],
                    'created_at': prompt['created_at'],
                    'updated_at': prompt['updated_at']
                })
            
            conn.commit()
            print(f"✅ {len(prompts)} prompts inseridos no banco na nuvem")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao inserir prompts: {e}")
        return False

def create_sample_prompts():
    """Cria prompts de exemplo se não houver prompts."""
    print("\n📝 CRIANDO PROMPTS DE EXEMPLO")
    print("=" * 50)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # Verificar se já existem prompts
            result = conn.execute(text("SELECT COUNT(*) FROM prompt_templates"))
            count = result.fetchone()[0]
            
            if count > 0:
                print(f"✅ Já existem {count} prompts no banco")
                return True
            
            # Criar prompts básicos
            sample_prompts = [
                {
                    'artifact_type': 'epic_detection_from_chunk',
                    'prompt_type': 'system',
                    'language': 'pt',
                    'content': 'Você é um especialista em análise de requisitos e detecção de épicos.',
                    'is_active': True
                },
                {
                    'artifact_type': 'epic_detection_from_chunk',
                    'prompt_type': 'user',
                    'language': 'pt',
                    'content': 'Analise o seguinte texto e identifique épicos: {chunk_text}',
                    'is_active': True
                },
                {
                    'artifact_type': 'user_story',
                    'prompt_type': 'system',
                    'language': 'pt',
                    'content': 'Você é um Product Owner especialista em criação de User Stories.',
                    'is_active': True
                },
                {
                    'artifact_type': 'user_story',
                    'prompt_type': 'user',
                    'language': 'pt',
                    'content': 'Crie User Stories baseadas na seguinte feature: {user_input}',
                    'is_active': True
                }
            ]
            
            for prompt in sample_prompts:
                conn.execute(text("""
                    INSERT INTO prompt_templates (
                        artifact_type, prompt_type, language, content, is_active
                    ) VALUES (
                        :artifact_type, :prompt_type, :language, :content, :is_active
                    )
                """), prompt)
            
            conn.commit()
            print(f"✅ {len(sample_prompts)} prompts de exemplo criados")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao criar prompts de exemplo: {e}")
        return False

def verify_migration():
    """Verifica se a migração foi bem-sucedida."""
    print("\n🔍 VERIFICANDO MIGRAÇÃO")
    print("=" * 50)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # Verificar tabelas
            inspector = inspect(engine)
            tables = inspector.get_table_names(schema='ingestor_api')
            print(f"✅ Tabelas no schema ingestor_api: {len(tables)}")
            
            # Verificar prompts
            result = conn.execute(text("SELECT COUNT(*) FROM prompt_templates"))
            prompt_count = result.fetchone()[0]
            print(f"✅ Prompts ativos: {prompt_count}")
            
            # Testar inserção de dados (com parent obrigatório)
            test_data = {
                'request_id': 'test-migration-' + datetime.now().strftime('%Y%m%d%H%M%S'),
                'parent': 1,  # Adicionar parent obrigatório
                'status': 'pending',
                'created_at': datetime.now()
            }
            
            conn.execute(text("""
                INSERT INTO requests (request_id, parent, status, created_at)
                VALUES (:request_id, :parent, :status, :created_at)
            """), test_data)
            
            conn.commit()
            print("✅ Teste de inserção bem-sucedido")
            
            # Limpar dados de teste
            conn.execute(text("DELETE FROM requests WHERE request_id LIKE 'test-migration-%'"))
            conn.commit()
            print("✅ Dados de teste removidos")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro na verificação: {e}")
        return False

def main():
    """Executa a migração completa."""
    print("🚀 MIGRAÇÃO PARA BANCO NA NUVEM")
    print("=" * 60)
    print(f"📊 URL do banco: {settings.DATABASE_URL}")
    print(f"📊 Schema: ingestor_api")
    print("=" * 60)
    
    # Etapa 1: Testar conexão
    if not test_cloud_connection():
        print("❌ Falha na conexão. Verifique as credenciais.")
        return False
    
    # Etapa 2: Criar schema e tabelas
    if not create_ingestor_schema():
        print("❌ Falha na criação do schema/tabelas.")
        return False
    
    # Etapa 3: Exportar prompts do banco local
    prompts = export_prompts_from_local()
    
    # Etapa 4: Inserir prompts no banco na nuvem
    if prompts:
        if not insert_prompts_to_cloud(prompts):
            print("❌ Falha na inserção de prompts.")
            return False
    else:
        # Criar prompts de exemplo se não houver prompts
        if not create_sample_prompts():
            print("❌ Falha na criação de prompts de exemplo.")
            return False
    
    # Etapa 5: Verificar migração
    if not verify_migration():
        print("❌ Falha na verificação da migração.")
        return False
    
    print("\n🎉 MIGRAÇÃO CONCLUÍDA COM SUCESSO!")
    print("=" * 60)
    print("✅ Schema 'ingestor_api' criado")
    print("✅ Todas as tabelas criadas")
    print("✅ Prompts migrados/criados")
    print("✅ Configuração testada")
    print("✅ Banco na nuvem pronto para uso")
    
    print("\n🚀 PRÓXIMOS PASSOS:")
    print("1. Reiniciar a aplicação: docker-compose up --build")
    print("2. Testar a interface: http://localhost:8501")
    print("3. Verificar logs: docker-compose logs -f preprocess_api")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
