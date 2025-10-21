import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Configurações do banco local
LOCAL_DATABASE_URL = "postgresql://postgres:adm1234@host.docker.internal:5432/postgres"

def check_local_schemas():
    print("🔍 VERIFICANDO SCHEMAS NO BANCO LOCAL")
    print("============================================================")
    
    # Conectar ao banco local
    engine = create_engine(LOCAL_DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        
        # Listar todos os schemas
        result = db.execute(text("""
            SELECT schema_name 
            FROM information_schema.schemata 
            WHERE schema_name NOT IN ('information_schema', 'pg_catalog', 'pg_toast')
            ORDER BY schema_name
        """)).fetchall()
        
        print("📊 Schemas encontrados:")
        for row in result:
            print(f"   - {row.schema_name}")
        
        # Verificar se existe tabela prompt_templates em algum schema
        for row in result:
            schema_name = row.schema_name
            try:
                count_result = db.execute(text(f"""
                    SELECT COUNT(*) 
                    FROM information_schema.tables 
                    WHERE table_schema = '{schema_name}' 
                    AND table_name = 'prompt_templates'
                """)).scalar()
                
                if count_result > 0:
                    # Contar prompts ativos
                    active_prompts = db.execute(text(f"""
                        SELECT COUNT(*) 
                        FROM {schema_name}.prompt_templates 
                        WHERE is_active = true
                    """)).scalar()
                    
                    print(f"✅ Schema '{schema_name}' tem tabela prompt_templates com {active_prompts} prompts ativos")
                    
                    # Mostrar alguns exemplos
                    examples = db.execute(text(f"""
                        SELECT artifact_type, prompt_type, language_code, is_active
                        FROM {schema_name}.prompt_templates
                        WHERE is_active = true
                        LIMIT 5
                    """)).fetchall()
                    
                    print(f"   Exemplos:")
                    for ex in examples:
                        print(f"     - {ex.artifact_type} ({ex.prompt_type}) - {ex.language_code}")
                
            except Exception as e:
                print(f"   ⚠️ Erro ao verificar schema '{schema_name}': {e}")
        
    except Exception as e:
        print(f"❌ Erro ao verificar schemas: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    check_local_schemas()
