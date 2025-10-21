import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def check_latest_requests():
    print("🔍 VERIFICANDO REQUESTS MAIS RECENTES")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Verificar requests mais recentes
        result = conn.execute(text("""
            SELECT request_id, status, task_type, artifact_type, parent, parent_type,
                   error_message, created_at, processed_at
            FROM ingestor_api.requests
            ORDER BY created_at DESC
            LIMIT 10
        """)).fetchall()
        
        print(f"📊 Requests encontradas: {len(result)}")
        
        if result:
            print("\n📋 Últimas requests:")
            for row in result:
                print(f"\n   🔄 Request ID: {row.request_id}")
                print(f"   📊 Status: {row.status}")
                print(f"   🎯 Task Type: {row.task_type}")
                print(f"   🎯 Artifact Type: {row.artifact_type}")
                print(f"   🔗 Parent: {row.parent} (Tipo: {row.parent_type})")
                print(f"   📅 Criado: {row.created_at}")
                print(f"   ✅ Processado: {row.processed_at}")
                if row.error_message:
                    print(f"   ❌ Erro: {row.error_message}")
        
        print(f"\n🎉 VERIFICAÇÃO CONCLUÍDA!")
        
    except Exception as e:
        print(f"❌ Erro ao verificar requests: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    check_latest_requests()
