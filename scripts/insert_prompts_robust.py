import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def insert_prompts_robust():
    print("📥 INSERINDO PROMPTS COM TRATAMENTO DE CARACTERES ESPECIAIS")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    
    try:
        # Ler o arquivo SQL
        sql_file = os.path.join(os.path.dirname(__file__), 'insert_all_prompts.sql')
        
        if not os.path.exists(sql_file):
            print(f"❌ Arquivo SQL não encontrado: {sql_file}")
            return
        
        print(f"📖 Lendo arquivo SQL: {sql_file}")
        
        with open(sql_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Dividir em comandos individuais
        commands = [cmd.strip() for cmd in sql_content.split(';') if cmd.strip() and not cmd.strip().startswith('--')]
        
        print(f"📊 Executando {len(commands)} comandos INSERT...")
        
        success_count = 0
        with engine.connect() as conn:
            # Limpar prompts existentes
            print("🧹 Limpando prompts existentes...")
            conn.execute(text("DELETE FROM ingestor_api.prompt_templates;"))
            conn.commit()
            print("✅ Prompts antigos removidos")
            
            # Executar comandos INSERT um por um com tratamento de erro
            for i, command in enumerate(commands, 1):
                try:
                    if command.strip():
                        # Usar executemany para comandos individuais
                        conn.execute(text(command))
                        success_count += 1
                        
                        # Commit a cada comando para evitar problemas de transação
                        conn.commit()
                        
                        if i % 5 == 0:  # Log a cada 5 comandos
                            print(f"   ✅ {i}/{len(commands)} comandos executados")
                            
                except Exception as e:
                    print(f"   ⚠️ Erro no comando {i}: {str(e)[:100]}...")
                    conn.rollback()
                    continue
            
            print(f"✅ {success_count} prompts inseridos com sucesso")
            
            # Verificar inserção
            total_prompts = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.prompt_templates;")).scalar()
            active_prompts = conn.execute(text("SELECT COUNT(*) FROM ingestor_api.prompt_templates WHERE is_active = true;")).scalar()
            
            print(f"\n📊 Verificação:")
            print(f"   - Total de prompts: {total_prompts}")
            print(f"   - Prompts ativos: {active_prompts}")
            
            # Mostrar resumo por tipo
            result = conn.execute(text("""
                SELECT artifact_type, language_code, COUNT(*) as count
                FROM ingestor_api.prompt_templates
                WHERE is_active = true
                GROUP BY artifact_type, language_code
                ORDER BY artifact_type, language_code
            """)).fetchall()
            
            print(f"\n📋 Resumo por tipo:")
            for row in result:
                print(f"   - {row.artifact_type} ({row.language_code}): {row.count} prompts")
        
        print(f"\n🎉 INSERÇÃO CONCLUÍDA COM SUCESSO!")
        print(f"✅ {active_prompts} prompts ativos inseridos no banco da nuvem")
        
    except Exception as e:
        print(f"❌ Erro ao inserir prompts: {e}")
        raise

if __name__ == "__main__":
    insert_prompts_robust()
