#!/usr/bin/env python3
"""
Script final para testar se a aplicação está usando o schema ingestor_api corretamente
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_main_app():
    """Testa se a aplicação principal está usando o schema ingestor_api"""
    print("🔍 Testando aplicação principal...")
    
    try:
        from app.database import get_db
        from app.models import PromptTemplate, Epic, Feature, UserStory, Task
        from sqlalchemy import text
        
        db = next(get_db())
        
        # Verificar schema atual
        result = db.execute(text("SELECT current_schema();"))
        current_schema = result.fetchone()[0]
        print(f"  📋 Schema atual: {current_schema}")
        
        # Verificar search_path
        result = db.execute(text("SHOW search_path;"))
        search_path = result.fetchone()[0]
        print(f"  🔍 Search path: {search_path}")
        
        # Contar registros em cada tabela
        tables = [
            ("PromptTemplate", PromptTemplate),
            ("Epic", Epic),
            ("Feature", Feature),
            ("UserStory", UserStory),
            ("Task", Task)
        ]
        
        print("  📊 Registros encontrados:")
        for table_name, model in tables:
            count = db.query(model).count()
            print(f"    • {table_name}: {count} registros")
        
        db.close()
        return current_schema == "ingestor_api"
        
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        return False

def test_streamlit_interface():
    """Testa se a interface Streamlit está usando o schema ingestor_api"""
    print("\n🧪 Testando interface Streamlit...")
    
    try:
        from streamlit_app.utils_streamlit.db_interface import get_db_session
        from sqlalchemy import text
        
        with get_db_session() as db:
            # Verificar schema atual
            result = db.execute(text("SELECT current_schema();"))
            current_schema = result.fetchone()[0]
            print(f"  📋 Schema atual: {current_schema}")
            
            # Verificar search_path
            result = db.execute(text("SHOW search_path;"))
            search_path = result.fetchone()[0]
            print(f"  🔍 Search path: {search_path}")
            
            # Testar busca de épicos
            result = db.execute(text("SELECT COUNT(*) FROM epics;"))
            epics_count = result.fetchone()[0]
            print(f"  📊 Épicos encontrados: {epics_count}")
            
            return current_schema == "ingestor_api"
            
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Testando configuração do schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Testar aplicação principal
    main_app_ok = test_main_app()
    
    # Testar interface Streamlit
    streamlit_ok = test_streamlit_interface()
    
    print("\n" + "=" * 60)
    print("📋 RESUMO DOS TESTES:")
    print(f"  {'✅' if main_app_ok else '❌'} Aplicação principal: {'OK' if main_app_ok else 'FALHA'}")
    print(f"  {'✅' if streamlit_ok else '❌'} Interface Streamlit: {'OK' if streamlit_ok else 'FALHA'}")
    
    if main_app_ok and streamlit_ok:
        print("\n🎉 SUCESSO! A aplicação está configurada para usar o schema 'ingestor_api'!")
        print("\n📋 Próximos passos:")
        print("  1. ✅ Schema 'ingestor_api' criado e populado")
        print("  2. ✅ Aplicação principal configurada")
        print("  3. ✅ Interface Streamlit configurada")
        print("  4. 🚀 Pronto para usar!")
        
        print("\n💡 Para testar:")
        print("  • Execute: docker-compose up --build")
        print("  • Acesse: http://localhost:8501")
        print("  • A aplicação agora usará os dados do schema 'ingestor_api'")
        
    else:
        print("\n❌ FALHA! Ainda há problemas na configuração.")
        print("   Verifique os erros acima e corrija antes de continuar.")
        sys.exit(1)

if __name__ == "__main__":
    main()
