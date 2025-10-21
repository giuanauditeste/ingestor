import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def comprehensive_schema_check():
    print("🔍 VERIFICAÇÃO COMPLETA E DEFINITIVA DO SCHEMA")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        inspector = inspect(engine)
        
        # Listar todas as tabelas
        tables = inspector.get_table_names(schema="ingestor_api")
        print(f"📊 Total de tabelas encontradas: {len(tables)}")
        
        # Verificar cada tabela individualmente
        for table_name in sorted(tables):
            print(f"\n📋 Tabela: {table_name}")
            
            # Obter colunas
            columns = inspector.get_columns(table_name, schema="ingestor_api")
            
            print(f"   📊 Total de colunas: {len(columns)}")
            
            # Listar todas as colunas
            for col in columns:
                nullable_str = "NULL" if col['nullable'] else "NOT NULL"
                default_str = f" DEFAULT {col['default']}" if col['default'] else ""
                auto_str = " AUTO_INCREMENT" if col.get('autoincrement') else ""
                
                print(f"   - {col['name']}: {col['type']} {nullable_str}{default_str}{auto_str}")
            
            # Obter chaves estrangeiras
            foreign_keys = inspector.get_foreign_keys(table_name, schema="ingestor_api")
            if foreign_keys:
                print(f"   🔗 Foreign Keys ({len(foreign_keys)}):")
                for fk in foreign_keys:
                    print(f"     - {fk['name']}: {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
            else:
                print(f"   🔗 Foreign Keys: Nenhuma")
        
        # Verificar se há dados nas tabelas principais
        print(f"\n📊 VERIFICAÇÃO DE DADOS:")
        
        main_tables = ['epics', 'features', 'user_stories', 'tasks']
        for table_name in main_tables:
            if table_name in tables:
                count = conn.execute(text(f"SELECT COUNT(*) FROM ingestor_api.{table_name};")).scalar()
                print(f"   - {table_name}: {count} registros")
        
        print(f"\n🎉 VERIFICAÇÃO COMPLETA CONCLUÍDA!")
        
    except Exception as e:
        print(f"❌ Erro durante verificação: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    comprehensive_schema_check()
