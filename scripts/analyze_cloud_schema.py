import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def analyze_cloud_schema():
    print("🔍 ANALISANDO SCHEMA DA NUVEM PARA COMPARAÇÃO")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        inspector = inspect(engine)
        
        # Listar todas as tabelas no schema da nuvem
        tables = inspector.get_table_names(schema="ingestor_api")
        print(f"📊 Tabelas encontradas no schema 'ingestor_api' da nuvem: {len(tables)}")
        
        schema_info = {}
        
        for table_name in sorted(tables):
            print(f"\n📋 Tabela: {table_name}")
            
            # Obter colunas
            columns = inspector.get_columns(table_name, schema="ingestor_api")
            schema_info[table_name] = []
            
            for col in columns:
                col_info = {
                    'name': col['name'],
                    'type': str(col['type']),
                    'nullable': col['nullable'],
                    'default': col.get('default'),
                    'autoincrement': col.get('autoincrement', False)
                }
                schema_info[table_name].append(col_info)
                
                nullable_str = "NULL" if col['nullable'] else "NOT NULL"
                default_str = f" DEFAULT {col['default']}" if col['default'] else ""
                auto_str = " AUTO_INCREMENT" if col.get('autoincrement') else ""
                
                print(f"   - {col['name']}: {col['type']} {nullable_str}{default_str}{auto_str}")
            
            # Obter chaves estrangeiras
            foreign_keys = inspector.get_foreign_keys(table_name, schema="ingestor_api")
            if foreign_keys:
                print(f"   🔗 Foreign Keys:")
                for fk in foreign_keys:
                    print(f"     - {fk['name']}: {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
        
        # Salvar informações em arquivo para comparação
        import json
        with open('scripts/cloud_schema_analysis.json', 'w', encoding='utf-8') as f:
            json.dump(schema_info, f, indent=2, default=str)
        
        print(f"\n✅ Análise salva em: scripts/cloud_schema_analysis.json")
        print(f"📊 Total de tabelas analisadas: {len(tables)}")
        
        return schema_info
        
    except Exception as e:
        print(f"❌ Erro ao analisar schema da nuvem: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    analyze_cloud_schema()
