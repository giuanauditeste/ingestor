import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_all_not_null_constraints():
    print("🔧 CORRIGINDO TODOS OS CONSTRAINTS NOT NULL INCORRETOS")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Lista de tabelas e colunas que devem ser NULLABLE
        nullable_columns = {
            'epics': ['request_id'],
            'features': ['epic_id'],
            'user_stories': ['feature_id'],
            'tasks': ['user_story_id'],
            'test_cases': ['parent'],
            'issues': ['user_story_id'],
            'pbis': ['feature_id'],
            'bugs': ['issue_id', 'user_story_id'],
            'actions': ['test_case_id'],
            'artifact_chunks': ['artifact_id', 'chunk_id'],
            'wbs': ['parent']
        }
        
        inspector = inspect(engine)
        
        for table_name, columns in nullable_columns.items():
            print(f"\n📊 Verificando tabela {table_name}...")
            
            # Verificar se a tabela existe
            tables = inspector.get_table_names(schema="ingestor_api")
            if table_name not in tables:
                print(f"   ⚠️ Tabela {table_name} não encontrada")
                continue
            
            # Obter colunas da tabela
            table_columns = inspector.get_columns(table_name, schema="ingestor_api")
            
            for column_name in columns:
                # Encontrar a coluna
                column_info = next((col for col in table_columns if col['name'] == column_name), None)
                
                if column_info:
                    print(f"   📋 Coluna {column_name}:")
                    print(f"      - Tipo: {column_info['type']}")
                    print(f"      - Nullable: {column_info['nullable']}")
                    
                    if not column_info['nullable']:
                        print(f"      🔧 Alterando {column_name} para ser NULLABLE...")
                        try:
                            conn.execute(text(f"ALTER TABLE ingestor_api.{table_name} ALTER COLUMN {column_name} DROP NOT NULL;"))
                            conn.commit()
                            print(f"      ✅ Coluna {column_name} agora é NULLABLE")
                        except Exception as e:
                            conn.rollback()
                            print(f"      ❌ Erro ao alterar {column_name}: {e}")
                    else:
                        print(f"      ✅ Coluna {column_name} já é NULLABLE")
                else:
                    print(f"   ⚠️ Coluna {column_name} não encontrada em {table_name}")
        
        print(f"\n🎉 CORREÇÃO DE CONSTRAINTS CONCLUÍDA!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao corrigir constraints: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    fix_all_not_null_constraints()
