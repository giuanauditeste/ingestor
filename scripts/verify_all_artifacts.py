import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def verify_all_artifacts():
    print("🔍 VERIFICANDO TODOS OS ARTEFATOS CRIADOS NO BANCO DA NUVEM")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Verificar épicos
        epics_result = conn.execute(text("""
            SELECT id, title, description, parent, parent_type, 
                   prompt_tokens, completion_tokens, created_at
            FROM ingestor_api.epics
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"📊 Épicos encontrados: {len(epics_result)}")
        
        if epics_result:
            print("\n📋 Últimos épicos criados:")
            for row in epics_result:
                print(f"\n   🎯 ID: {row.id}")
                print(f"   📝 Título: {row.title}")
                print(f"   📄 Descrição: {row.description[:100]}..." if row.description and len(row.description) > 100 else f"   📄 Descrição: {row.description}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   🎛️ Tokens: {row.prompt_tokens} + {row.completion_tokens}")
                print(f"   📅 Criado: {row.created_at}")
        
        # Verificar features
        features_result = conn.execute(text("""
            SELECT id, title, description, parent, parent_type, 
                   prompt_tokens, completion_tokens, created_at
            FROM ingestor_api.features
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"\n📊 Features encontradas: {len(features_result)}")
        
        if features_result:
            print("\n📋 Últimas features criadas:")
            for row in features_result:
                print(f"\n   🎯 ID: {row.id}")
                print(f"   📝 Título: {row.title}")
                print(f"   📄 Descrição: {row.description[:100]}..." if row.description and len(row.description) > 100 else f"   📄 Descrição: {row.description}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   🎛️ Tokens: {row.prompt_tokens} + {row.completion_tokens}")
                print(f"   📅 Criado: {row.created_at}")
        
        # Verificar user stories
        user_stories_result = conn.execute(text("""
            SELECT id, title, description, parent, parent_type, 
                   prompt_tokens, completion_tokens, created_at
            FROM ingestor_api.user_stories
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"\n📊 User Stories encontradas: {len(user_stories_result)}")
        
        if user_stories_result:
            print("\n📋 Últimas user stories criadas:")
            for row in user_stories_result:
                print(f"\n   🎯 ID: {row.id}")
                print(f"   📝 Título: {row.title}")
                print(f"   📄 Descrição: {row.description[:100]}..." if row.description and len(row.description) > 100 else f"   📄 Descrição: {row.description}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   🎛️ Tokens: {row.prompt_tokens} + {row.completion_tokens}")
                print(f"   📅 Criado: {row.created_at}")
        
        # Verificar tasks
        tasks_result = conn.execute(text("""
            SELECT id, title, description, parent, parent_type, 
                   prompt_tokens, completion_tokens, created_at
            FROM ingestor_api.tasks
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"\n📊 Tasks encontradas: {len(tasks_result)}")
        
        if tasks_result:
            print("\n📋 Últimas tasks criadas:")
            for row in tasks_result:
                print(f"\n   🎯 ID: {row.id}")
                print(f"   📝 Título: {row.title}")
                print(f"   📄 Descrição: {row.description[:100]}..." if row.description and len(row.description) > 100 else f"   📄 Descrição: {row.description}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   🎛️ Tokens: {row.prompt_tokens} + {row.completion_tokens}")
                print(f"   📅 Criado: {row.created_at}")
        
        # Resumo geral
        total_epics = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.epics;")).scalar()
        total_features = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.features;")).scalar()
        total_user_stories = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.user_stories;")).scalar()
        total_tasks = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.tasks;")).scalar()
        
        print(f"\n📊 RESUMO GERAL:")
        print(f"   🎯 Épicos: {total_epics}")
        print(f"   🎯 Features: {total_features}")
        print(f"   🎯 User Stories: {total_user_stories}")
        print(f"   🎯 Tasks: {total_tasks}")
        
        print(f"\n🎉 VERIFICAÇÃO CONCLUÍDA!")
        
    except Exception as e:
        print(f"❌ Erro ao verificar artefatos: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    verify_all_artifacts()
