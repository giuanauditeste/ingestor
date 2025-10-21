#!/usr/bin/env python3
"""
Script para testar a conexão com o banco na nuvem com as credenciais corretas.
"""

import psycopg2
from sqlalchemy import create_engine, text

def test_cloud_connection():
    """Testa a conexão com as credenciais corretas."""
    
    # Credenciais corretas do .env
    configs = [
        {
            "name": "Configuração Correta - URL do .env",
            "url": "postgresql://webadmin:CDgmd5xQQk@node216106-env-3639711.sp1.br.saveincloud.net.br:13897/postgres"
        },
        {
            "name": "Configuração com Schema",
            "url": "postgresql://webadmin:CDgmd5xQQk@node216106-env-3639711.sp1.br.saveincloud.net.br:13897/postgres?options=-csearch_path=ingestor_api,public"
        }
    ]
    
    print("🔍 TESTANDO CONEXÕES COM BANCO NA NUVEM (CREDENCIAIS CORRETAS)")
    print("=" * 70)
    
    for config in configs:
        print(f"\n📊 {config['name']}")
        print(f"URL: {config['url'].replace('CDgmd5xQQk', '***')}")
        
        try:
            # Teste com psycopg2
            conn = psycopg2.connect(config['url'])
            cursor = conn.cursor()
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]
            print(f"✅ Conexão bem-sucedida com psycopg2")
            print(f"📊 Versão: {version}")
            
            # Verificar schemas existentes
            cursor.execute("""
                SELECT schema_name 
                FROM information_schema.schemata 
                WHERE schema_name IN ('public', 'ingestor_api')
                ORDER BY schema_name
            """)
            schemas = [row[0] for row in cursor.fetchall()]
            print(f"📊 Schemas disponíveis: {schemas}")
            
            cursor.close()
            conn.close()
            
            # Teste com SQLAlchemy
            engine = create_engine(config['url'])
            with engine.connect() as conn:
                result = conn.execute(text("SELECT current_database(), current_user, current_schema();"))
                db_name, user, schema = result.fetchone()
                print(f"✅ Conexão bem-sucedida com SQLAlchemy")
                print(f"📊 Banco: {db_name}, Usuário: {user}, Schema: {schema}")
            
            return config['url']
            
        except Exception as e:
            print(f"❌ Erro: {e}")
    
    return None

if __name__ == "__main__":
    working_url = test_cloud_connection()
    if working_url:
        print(f"\n🎉 CONEXÃO FUNCIONANDO!")
        print(f"URL: {working_url}")
        print(f"\n🚀 Próximo passo: Executar migração")
    else:
        print(f"\n❌ NENHUMA CONFIGURAÇÃO FUNCIONOU")
        print("Verifique as credenciais e configurações do banco na nuvem.")
