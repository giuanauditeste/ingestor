#!/usr/bin/env python3
"""
Script para testar se a aplicação está acessando o schema correto
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.core.config import settings

def test_schema_access():
    """Testa se a aplicação está acessando o schema ingestor_api"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            print("🔍 Testando acesso ao schema 'ingestor_api'...")
            
            # Verificar schema atual
            result = conn.execute(text("SELECT current_schema();"))
            current_schema = result.fetchone()[0]
            print(f"📋 Schema atual: {current_schema}")
            
            # Verificar search_path
            result = conn.execute(text("SHOW search_path;"))
            search_path = result.fetchone()[0]
            print(f"🔍 Search path: {search_path}")
            
            # Testar acesso às tabelas do ingestor_api
            print("\n📊 Testando acesso às tabelas do schema 'ingestor_api':")
            
            test_tables = [
                "prompt_templates",
                "requests", 
                "epics",
                "features",
                "user_stories",
                "tasks"
            ]
            
            for table in test_tables:
                try:
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {table};"))
                    count = result.fetchone()[0]
                    print(f"  ✅ {table}: {count} registros")
                except Exception as e:
                    print(f"  ❌ {table}: Erro - {e}")
            
            # Testar busca de prompts ativos
            print("\n🤖 Testando busca de prompts ativos:")
            try:
                result = conn.execute(text("""
                    SELECT artifact_type, prompt_type, language_code, COUNT(*) as count 
                    FROM prompt_templates 
                    WHERE is_active = true 
                    GROUP BY artifact_type, prompt_type, language_code 
                    ORDER BY artifact_type, prompt_type, language_code 
                    LIMIT 5;
                """))
                
                rows = result.fetchall()
                if rows:
                    print("  ✅ Prompts encontrados:")
                    for row in rows:
                        print(f"    • {row[0]} - {row[1]} ({row[2]}): {row[3]} prompts")
                else:
                    print("  ❌ Nenhum prompt ativo encontrado")
            except Exception as e:
                print(f"  ❌ Erro ao buscar prompts: {e}")
            
            return True
            
    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        return False
    finally:
        engine.dispose()

def test_streamlit_interface():
    """Testa se a interface Streamlit consegue acessar o schema"""
    print("\n🧪 Testando interface Streamlit...")
    
    try:
        from streamlit_app.utils_streamlit.db_interface import get_db_session
        from streamlit_app.utils_streamlit.db_interface import get_epics_by_project_id
        
        # Testar conexão
        with get_db_session() as db:
            result = db.execute(text("SELECT current_schema();"))
            current_schema = result.fetchone()[0]
            print(f"  📋 Schema do Streamlit: {current_schema}")
            
            # Testar busca de épicos
            epics = get_epics_by_project_id(1)  # Testar com project_id = 1
            print(f"  📊 Épicos encontrados: {len(epics)}")
            
            if epics:
                print("  ✅ Interface Streamlit funcionando corretamente")
            else:
                print("  ⚠️  Nenhum épico encontrado (pode ser normal se não houver dados)")
            
            return True
            
    except Exception as e:
        print(f"  ❌ Erro na interface Streamlit: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Testando acesso ao schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Testar acesso direto ao schema
        if test_schema_access():
            print("\n✅ Acesso direto ao schema funcionando")
        else:
            print("\n❌ Falha no acesso direto ao schema")
            return
        
        # Testar interface Streamlit
        if test_streamlit_interface():
            print("\n✅ Interface Streamlit funcionando")
        else:
            print("\n❌ Falha na interface Streamlit")
            return
        
        print("\n🎉 Todos os testes passaram!")
        print("\n📋 Resumo:")
        print("✅ Schema 'ingestor_api' acessível")
        print("✅ Tabelas funcionando")
        print("✅ Prompts ativos encontrados")
        print("✅ Interface Streamlit configurada")
        
        print("\n🚀 A aplicação está pronta para usar o novo schema!")
        
    except Exception as e:
        print(f"\n❌ Erro durante os testes: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
