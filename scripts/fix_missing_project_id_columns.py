import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_missing_project_id_columns():
    print("🔧 CORRIGINDO COLUNAS project_id FALTANTES EM TODAS AS TABELAS")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Lista de tabelas que devem ter project_id
        tables_with_project_id = [
            'user_stories', 'tasks', 'test_cases', 'issues', 'pbis', 'bugs', 'actions', 'wbs'
        ]
        
        inspector = inspect(engine)
        
        for table_name in tables_with_project_id:
            print(f"\n📊 Verificando tabela {table_name}...")
            
            # Verificar se a tabela existe
            tables = inspector.get_table_names(schema="ingestor_api")
            if table_name not in tables:
                print(f"   ⚠️ Tabela {table_name} não encontrada")
                continue
            
            # Obter colunas da tabela
            table_columns = inspector.get_columns(table_name, schema="ingestor_api")
            
            # Verificar se project_id existe
            project_id_col = next((col for col in table_columns if col['name'] == 'project_id'), None)
            
            if project_id_col:
                print(f"   ✅ Coluna project_id já existe")
            else:
                print(f"   🔧 Adicionando coluna project_id...")
                try:
                    conn.execute(text(f"ALTER TABLE ingestor_api.{table_name} ADD COLUMN project_id UUID;"))
                    conn.commit()
                    print(f"   ✅ Coluna project_id adicionada")
                except Exception as e:
                    conn.rollback()
                    print(f"   ❌ Erro ao adicionar project_id: {e}")
        
        print(f"\n🎉 CORREÇÃO DE COLUNAS project_id CONCLUÍDA!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao corrigir colunas project_id: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    fix_missing_project_id_columns()
