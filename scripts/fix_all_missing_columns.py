import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_all_missing_columns():
    print("🔧 CORRIGINDO TODAS AS COLUNAS FALTANTES EM TODAS AS TABELAS")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Definir todas as colunas que devem existir em cada tabela
        table_columns = {
            'user_stories': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'tasks': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'test_cases': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'issues': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'pbis': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'bugs': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'actions': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ],
            'wbs': [
                ('version', 'INTEGER', True, 1),
                ('is_active', 'BOOLEAN', True, 'true')
            ]
        }
        
        inspector = inspect(engine)
        
        for table_name, columns_to_add in table_columns.items():
            print(f"\n📊 Verificando tabela {table_name}...")
            
            # Verificar se a tabela existe
            tables = inspector.get_table_names(schema="ingestor_api")
            if table_name not in tables:
                print(f"   ⚠️ Tabela {table_name} não encontrada")
                continue
            
            # Obter colunas existentes
            existing_columns = inspector.get_columns(table_name, schema="ingestor_api")
            existing_column_names = [col['name'] for col in existing_columns]
            
            for column_name, column_type, nullable, default in columns_to_add:
                if column_name in existing_column_names:
                    print(f"   ✅ Coluna {column_name} já existe")
                else:
                    print(f"   🔧 Adicionando coluna {column_name}...")
                    try:
                        alter_sql = f"ALTER TABLE ingestor_api.{table_name} ADD COLUMN {column_name} {column_type}"
                        if not nullable:
                            alter_sql += " NOT NULL"
                        if default is not None:
                            alter_sql += f" DEFAULT {default}"
                        
                        conn.execute(text(alter_sql))
                        conn.commit()
                        print(f"   ✅ Coluna {column_name} adicionada")
                    except Exception as e:
                        conn.rollback()
                        print(f"   ❌ Erro ao adicionar {column_name}: {e}")
        
        print(f"\n🎉 CORREÇÃO DE TODAS AS COLUNAS CONCLUÍDA!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao corrigir colunas: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    fix_all_missing_columns()
