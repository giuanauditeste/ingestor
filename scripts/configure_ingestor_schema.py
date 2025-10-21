#!/usr/bin/env python3
"""
Script para configurar a aplicação para usar o novo schema 'ingestor_api'.
Este script modifica a configuração do banco de dados para apontar para o novo schema.
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

def get_database_connection():
    """Cria conexão com o banco de dados"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, SessionLocal()

def configure_application_schema():
    """Configura a aplicação para usar o schema ingestor_api"""
    engine, SessionLocal = get_database_connection()
    
    try:
        with engine.connect() as conn:
            print("🔧 Configurando aplicação para usar schema 'ingestor_api'...")
            
            # Definir o schema padrão para a aplicação
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            
            # Verificar se conseguimos acessar as tabelas
            print("🔍 Verificando acesso às tabelas...")
            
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
            
            conn.commit()
            print("✅ Configuração concluída!")
            
    except Exception as e:
        print(f"❌ Erro na configuração: {e}")
        raise
    finally:
        engine.dispose()

def create_schema_config_file():
    """Cria arquivo de configuração para o schema"""
    config_content = f"""# Configuração do Schema Ingestor API
# Gerado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

# Para usar o novo schema 'ingestor_api', adicione esta linha ao seu .env:
# DATABASE_URL_SCHEMA=ingestor_api

# Ou modifique sua DATABASE_URL existente para incluir o schema:
# DATABASE_URL=postgresql://user:password@host:port/database?options=-csearch_path=ingestor_api,public

# Alternativamente, você pode definir o schema padrão na conexão:
# ALTER DATABASE your_database_name SET search_path TO ingestor_api, public;

# Para verificar se está funcionando:
# SELECT current_schema();
# SHOW search_path;
"""
    
    with open("scripts/schema_config.txt", "w", encoding="utf-8") as f:
        f.write(config_content)
    
    print("📄 Arquivo de configuração criado: scripts/schema_config.txt")

def test_application_connection():
    """Testa a conexão da aplicação com o novo schema"""
    print("🧪 Testando conexão da aplicação...")
    
    try:
        from app.database import get_db
        from app.models import PromptTemplate, Request, Epic
        
        # Testar conexão básica
        db = next(get_db())
        
        # Testar consultas básicas
        prompt_count = db.query(PromptTemplate).count()
        request_count = db.query(Request).count()
        epic_count = db.query(Epic).count()
        
        print(f"  ✅ Conexão OK")
        print(f"  📊 PromptTemplates: {prompt_count}")
        print(f"  📊 Requests: {request_count}")
        print(f"  📊 Epics: {epic_count}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"  ❌ Erro na conexão: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Configurando aplicação para o novo schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Configurar schema na aplicação
        configure_application_schema()
        
        # Criar arquivo de configuração
        create_schema_config_file()
        
        # Testar conexão
        if test_application_connection():
            print("\n🎉 Configuração concluída com sucesso!")
            print("\n📋 Instruções:")
            print("1. A aplicação está configurada para usar o schema 'ingestor_api'")
            print("2. Execute o script de inserção de prompts se ainda não fez")
            print("3. Teste todas as funcionalidades da API")
            print("4. Consulte scripts/schema_config.txt para configurações adicionais")
        else:
            print("\n❌ Falha no teste de conexão")
            
    except Exception as e:
        print(f"\n❌ Erro durante a configuração: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
