import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Configurações do banco local
LOCAL_DATABASE_URL = "postgresql://postgres:adm1234@host.docker.internal:5432/postgres"
LOCAL_SCHEMA = "ingestor_api"

def analyze_local_schema():
    print("🔍 ANALISANDO SCHEMA LOCAL PARA COMPARAÇÃO")
    print("============================================================")
    
    # Conectar ao banco local
    engine = create_engine(LOCAL_DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        inspector = inspect(engine)
        
        # Listar todas as tabelas no schema local
        tables = inspector.get_table_names(schema=LOCAL_SCHEMA)
        print(f"📊 Tabelas encontradas no schema '{LOCAL_SCHEMA}': {len(tables)}")
        
        schema_info = {}
        
        for table_name in sorted(tables):
            print(f"\n📋 Tabela: {table_name}")
            
            # Obter colunas
            columns = inspector.get_columns(table_name, schema=LOCAL_SCHEMA)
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
            foreign_keys = inspector.get_foreign_keys(table_name, schema=LOCAL_SCHEMA)
            if foreign_keys:
                print(f"   🔗 Foreign Keys:")
                for fk in foreign_keys:
                    print(f"     - {fk['name']}: {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
        
        # Salvar informações em arquivo para comparação
        import json
        with open('scripts/local_schema_analysis.json', 'w', encoding='utf-8') as f:
            json.dump(schema_info, f, indent=2, default=str)
        
        print(f"\n✅ Análise salva em: scripts/local_schema_analysis.json")
        print(f"📊 Total de tabelas analisadas: {len(tables)}")
        
        return schema_info
        
    except Exception as e:
        print(f"❌ Erro ao analisar schema local: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    analyze_local_schema()
