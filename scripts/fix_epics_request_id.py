import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_epics_request_id():
    print("🔧 CORRIGINDO COLUNA request_id NA TABELA epics")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Verificar se a coluna request_id existe e é NOT NULL
        inspector = inspect(engine)
        columns = inspector.get_columns("epics", schema="ingestor_api")
        
        request_id_col = next((col for col in columns if col['name'] == 'request_id'), None)
        
        if request_id_col:
            print(f"📊 Coluna request_id encontrada:")
            print(f"   - Tipo: {request_id_col['type']}")
            print(f"   - Nullable: {request_id_col['nullable']}")
            print(f"   - Default: {request_id_col.get('default')}")
            
            if not request_id_col['nullable']:
                print("🔧 Alterando request_id para ser NULLABLE...")
                conn.execute(text("ALTER TABLE ingestor_api.epics ALTER COLUMN request_id DROP NOT NULL;"))
                conn.commit()
                print("✅ Coluna request_id agora é NULLABLE")
            else:
                print("✅ Coluna request_id já é NULLABLE")
        else:
            print("❌ Coluna request_id não encontrada")
        
        # Verificar se há dados na tabela epics
        count_result = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.epics;")).scalar()
        print(f"\n📊 Total de épicos na tabela: {count_result}")
        
        if count_result > 0:
            print("📋 Épicos existentes:")
            result = conn.execute(text("""
                SELECT id, title, request_id, session_id, created_at
                FROM ingestor_api.epics
                ORDER BY created_at DESC
                LIMIT 5
            """)).fetchall()
            
            for row in result:
                print(f"   🎯 ID: {row.id} - {row.title}")
                print(f"      Request ID: {row.request_id}")
                print(f"      Session ID: {row.session_id}")
                print(f"      Criado: {row.created_at}")
        
        print(f"\n🎉 CORREÇÃO CONCLUÍDA!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao corrigir coluna request_id: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    fix_epics_request_id()
