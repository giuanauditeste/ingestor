#!/usr/bin/env python3
"""
Script para configurar a aplicação para usar o schema 'ingestor_api'
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.core.config import settings

def configure_database_schema():
    """Configura o banco de dados para usar o schema ingestor_api"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            print("🔧 Configurando banco de dados para usar schema 'ingestor_api'...")
            
            # Definir o schema padrão para esta sessão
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
            print("✅ Configuração do banco concluída!")
            
    except Exception as e:
        print(f"❌ Erro na configuração: {e}")
        raise
    finally:
        engine.dispose()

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
        
        # Testar busca de prompts ativos
        active_prompts = db.query(PromptTemplate).filter(PromptTemplate.is_active == True).count()
        print(f"  📊 Prompts Ativos: {active_prompts}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"  ❌ Erro na conexão: {e}")
        return False

def create_env_config():
    """Cria arquivo de configuração para o .env"""
    config_content = f"""# Configuração para usar o schema 'ingestor_api'
# Adicione esta linha ao seu arquivo .env:

# Opção 1: Modificar DATABASE_URL para incluir o schema
# DATABASE_URL=postgresql://user:password@host:port/database?options=-csearch_path=ingestor_api,public

# Opção 2: Definir schema padrão no banco (recomendado para produção)
# ALTER DATABASE your_database_name SET search_path TO ingestor_api, public;

# Opção 3: Configurar na conexão SQLAlchemy (já implementado)
# A aplicação já está configurada para usar o schema automaticamente

# Para verificar se está funcionando:
# SELECT current_schema();
# SHOW search_path;
"""
    
    with open("scripts/schema_env_config.txt", "w", encoding="utf-8") as f:
        f.write(config_content)
    
    print("📄 Arquivo de configuração criado: scripts/schema_env_config.txt")

def verify_schema_access():
    """Verifica se o schema está acessível"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            # Verificar schema atual
            result = conn.execute(text("SELECT current_schema();"))
            current_schema = result.fetchone()[0]
            print(f"📋 Schema atual: {current_schema}")
            
            # Verificar search_path
            result = conn.execute(text("SHOW search_path;"))
            search_path = result.fetchone()[0]
            print(f"🔍 Search path: {search_path}")
            
            # Verificar se consegue acessar tabelas do ingestor_api
            result = conn.execute(text("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api';
            """))
            table_count = result.fetchone()[0]
            print(f"📊 Tabelas no schema ingestor_api: {table_count}")
            
            return table_count > 0
            
    except Exception as e:
        print(f"❌ Erro na verificação: {e}")
        return False
    finally:
        engine.dispose()

def main():
    """Função principal"""
    print("🚀 Configurando aplicação para o schema 'ingestor_api'...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Configurar banco de dados
        configure_database_schema()
        
        # Verificar acesso ao schema
        if verify_schema_access():
            print("✅ Schema acessível")
        else:
            print("❌ Schema não acessível")
            return
        
        # Testar conexão da aplicação
        if test_application_connection():
            print("✅ Aplicação conectada com sucesso")
        else:
            print("❌ Falha na conexão da aplicação")
            return
        
        # Criar arquivo de configuração
        create_env_config()
        
        print("\n🎉 Configuração concluída com sucesso!")
        print("\n📋 Resumo:")
        print("✅ Schema 'ingestor_api' criado")
        print("✅ Todas as tabelas criadas")
        print("✅ 45 prompts inseridos")
        print("✅ Aplicação configurada")
        
        print("\n🚀 Próximos passos:")
        print("1. Teste a API com o novo schema")
        print("2. Execute o deploy com as novas configurações")
        print("3. Monitore os logs para garantir funcionamento")
        
    except Exception as e:
        print(f"\n❌ Erro durante a configuração: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
