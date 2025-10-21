import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def verify_epics_created():
    print("🔍 VERIFICANDO ÉPICOS CRIADOS NO BANCO DA NUVEM")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Verificar épicos criados
        result = conn.execute(text("""
            SELECT id, title, description, parent, parent_type, 
                   prompt_tokens, completion_tokens, created_at
            FROM ingestor_api.epics
            ORDER BY created_at DESC
            LIMIT 10
        """)).fetchall()
        
        print(f"📊 Épicos encontrados: {len(result)}")
        
        if result:
            print("\n📋 Últimos épicos criados:")
            for row in result:
                print(f"\n   🎯 ID: {row.id}")
                print(f"   📝 Título: {row.title}")
                print(f"   📄 Descrição: {row.description[:100]}..." if row.description and len(row.description) > 100 else f"   📄 Descrição: {row.description}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   🎛️ Tokens: {row.prompt_tokens} + {row.completion_tokens}")
                print(f"   📅 Criado: {row.created_at}")
        else:
            print("❌ Nenhum épico encontrado")
        
        # Verificar requests
        requests_result = conn.execute(text("""
            SELECT request_id, status, task_type, created_at
            FROM ingestor_api.requests
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"\n📊 Requests encontrados: {len(requests_result)}")
        
        if requests_result:
            print("\n📋 Últimas requests:")
            for row in requests_result:
                print(f"   🔄 {row.request_id} - {row.status} ({row.task_type}) - {row.created_at}")
        
        # Verificar document_chunks
        chunks_result = conn.execute(text("""
            SELECT COUNT(*) as total_chunks
            FROM ingestor_api.document_chunks
        """)).scalar()
        
        print(f"\n📊 Total de chunks: {chunks_result}")
        
        print(f"\n🎉 VERIFICAÇÃO CONCLUÍDA!")
        
    except Exception as e:
        print(f"❌ Erro ao verificar épicos: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    verify_epics_created()
