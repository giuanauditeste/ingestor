import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from datetime import datetime

# Configurações do banco local
LOCAL_DATABASE_URL = "postgresql://postgres:adm1234@host.docker.internal:5432/postgres"
LOCAL_SCHEMA = "ingestor_api"

def export_all_prompts_from_local():
    print("📥 EXPORTANDO TODOS OS PROMPTS DO BANCO LOCAL")
    print("============================================================")
    
    # Conectar ao banco local
    engine = create_engine(LOCAL_DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        
        # Buscar todos os prompts ativos
        result = db.execute(text(f"""
            SELECT artifact_type, prompt_type, language_code, content, version, is_active, created_at, updated_at
            FROM {LOCAL_SCHEMA}.prompt_templates
            WHERE is_active = true
            ORDER BY artifact_type, language_code, prompt_type
        """)).fetchall()
        
        print(f"📊 Total de prompts encontrados: {len(result)}")
        
        if not result:
            print("❌ Nenhum prompt encontrado no banco local")
            return
        
        # Criar arquivo SQL para inserção
        sql_file = "scripts/insert_all_prompts.sql"
        with open(sql_file, 'w', encoding='utf-8') as f:
            f.write("-- Script para inserir todos os prompts do banco local\n")
            f.write(f"-- Gerado em: {datetime.now()}\n\n")
            
            for row in result:
                # Escapar aspas simples no conteúdo
                content_escaped = row.content.replace("'", "''")
                
                f.write(f"""INSERT INTO prompt_templates (artifact_type, prompt_type, language_code, content, version, is_active, created_at, updated_at)
VALUES ('{row.artifact_type}', '{row.prompt_type}', '{row.language_code}', '{content_escaped}', '{row.version}', {row.is_active}, '{row.created_at}', '{row.updated_at}');

""")
        
        print(f"✅ Script SQL criado: {sql_file}")
        
        # Mostrar resumo dos prompts
        print("\n📋 Resumo dos prompts por tipo:")
        prompt_counts = {}
        for row in result:
            key = f"{row.artifact_type} ({row.language_code})"
            prompt_counts[key] = prompt_counts.get(key, 0) + 1
        
        for key, count in prompt_counts.items():
            print(f"   - {key}: {count} prompts")
        
        print(f"\n🎉 EXPORTAÇÃO CONCLUÍDA!")
        print(f"✅ {len(result)} prompts exportados para {sql_file}")
        
    except Exception as e:
        print(f"❌ Erro ao exportar prompts: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    export_all_prompts_from_local()
