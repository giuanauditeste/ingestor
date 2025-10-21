#!/usr/bin/env python3
"""
Script para inserir os prompts exportados no novo schema ingestor_api
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.core.config import settings

def insert_prompts():
    """Insere os prompts no schema ingestor_api"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            print("🚀 Inserindo prompts no schema 'ingestor_api'...")
            
            # Definir o schema padrão
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            
            # Ler o arquivo SQL de inserção de prompts
            sql_files = [f for f in os.listdir("scripts") if f.startswith("insert_prompts_") and f.endswith(".sql")]
            
            if not sql_files:
                print("❌ Nenhum arquivo de inserção de prompts encontrado")
                return False
            
            # Usar o arquivo mais recente
            latest_file = sorted(sql_files)[-1]
            sql_file_path = f"scripts/{latest_file}"
            
            print(f"📄 Usando arquivo: {latest_file}")
            
            with open(sql_file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
            
            # Executar o SQL
            conn.execute(text(sql_content))
            conn.commit()
            
            # Verificar quantos prompts foram inseridos
            result = conn.execute(text("SELECT COUNT(*) FROM prompt_templates;"))
            count = result.fetchone()[0]
            
            print(f"✅ {count} prompts inseridos com sucesso!")
            
            # Mostrar resumo por tipo de artefato
            result = conn.execute(text("""
                SELECT artifact_type, prompt_type, language_code, COUNT(*) as count 
                FROM prompt_templates 
                GROUP BY artifact_type, prompt_type, language_code 
                ORDER BY artifact_type, prompt_type, language_code;
            """))
            
            print("\n📊 Resumo dos prompts inseridos:")
            for row in result.fetchall():
                print(f"  • {row[0]} - {row[1]} ({row[2]}): {row[3]} prompts")
            
            return True
            
    except Exception as e:
        print(f"❌ Erro ao inserir prompts: {e}")
        return False
    finally:
        engine.dispose()

def verify_prompts():
    """Verifica se os prompts foram inseridos corretamente"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            
            # Verificar se há prompts ativos
            result = conn.execute(text("SELECT COUNT(*) FROM prompt_templates WHERE is_active = true;"))
            active_count = result.fetchone()[0]
            
            print(f"✅ {active_count} prompts ativos encontrados")
            
            # Verificar tipos de artefatos
            result = conn.execute(text("""
                SELECT DISTINCT artifact_type 
                FROM prompt_templates 
                WHERE is_active = true 
                ORDER BY artifact_type;
            """))
            
            artifact_types = [row[0] for row in result.fetchall()]
            print(f"📋 Tipos de artefatos: {', '.join(artifact_types)}")
            
            return active_count > 0
            
    except Exception as e:
        print(f"❌ Erro na verificação: {e}")
        return False
    finally:
        engine.dispose()

def main():
    """Função principal"""
    print("🚀 Inserindo prompts no schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Inserir prompts
        if insert_prompts():
            # Verificar se foi inserido corretamente
            if verify_prompts():
                print("\n🎉 Prompts inseridos com sucesso!")
                print("\n📋 Próximos passos:")
                print("1. Configure a aplicação para usar o schema 'ingestor_api'")
                print("2. Teste a API com o novo schema")
                print("3. Verifique se todos os endpoints estão funcionando")
            else:
                print("\n❌ Falha na verificação dos prompts")
        else:
            print("\n❌ Falha na inserção dos prompts")
            
    except Exception as e:
        print(f"\n❌ Erro durante a inserção: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
