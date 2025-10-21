import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_task_column_name():
    print("🔧 CORRIGINDO NOME DA COLUNA NA TABELA tasks")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        print("   - Renomeando a coluna de 'professional_indicated' para 'professional_direction'...")
        try:
            # Primeiro, verificar se a coluna 'professional_indicated' existe
            inspector = inspect(engine)
            columns = inspector.get_columns('tasks', schema='ingestor_api')
            if any(c['name'] == 'professional_indicated' for c in columns):
                conn.execute(text("ALTER TABLE ingestor_api.tasks RENAME COLUMN professional_indicated TO professional_direction;"))
                conn.commit()
                print("   ✅ Coluna renomeada com sucesso!")
            elif any(c['name'] == 'professional_direction' for c in columns):
                print("   ✅ A coluna 'professional_direction' já existe. Nenhuma ação necessária.")
            else:
                 print("   ❌ Nenhuma das colunas ('professional_indicated' ou 'professional_direction') foi encontrada.")

        except Exception as e:
            conn.rollback()
            print(f"   ❌ Erro ao renomear a coluna: {e}")

        print(f"\n🎉 CORREÇÃO CONCLUÍDA!")
        
    except Exception as e:
        if db.is_active:
            db.rollback()
        print(f"❌ Erro ao corrigir a tabela tasks: {e}")
        raise
    finally:
        if db.is_active:
            db.close()

if __name__ == "__main__":
    fix_task_column_name()
