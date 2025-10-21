#!/usr/bin/env python3
"""
Script para testar a conexão com o banco na nuvem.
"""

import psycopg2
from sqlalchemy import create_engine, text

def test_cloud_connection():
    """Testa diferentes configurações de conexão."""
    
    # Configurações possíveis
    configs = [
        {
            "name": "Configuração 1 - URL completa",
            "url": "postgresql://webadmin:CDgmd5xQQk@node230859-newdatabase.sp1.br.saveincloud.net.br:11330/postgres"
        },
        {
            "name": "Configuração 2 - Sem porta",
            "url": "postgresql://webadmin:CDgmd5xQQk@node230859-newdatabase.sp1.br.saveincloud.net.br/postgres"
        },
        {
            "name": "Configuração 3 - Com schema",
            "url": "postgresql://webadmin:CDgmd5xQQk@node230859-newdatabase.sp1.br.saveincloud.net.br:11330/postgres?options=-csearch_path=ingestor_api,public"
        }
    ]
    
    print("🔍 TESTANDO CONEXÕES COM BANCO NA NUVEM")
    print("=" * 60)
    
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
            cursor.close()
            conn.close()
            
            # Teste com SQLAlchemy
            engine = create_engine(config['url'])
            with engine.connect() as conn:
                result = conn.execute(text("SELECT current_database(), current_user;"))
                db_name, user = result.fetchone()
                print(f"✅ Conexão bem-sucedida com SQLAlchemy")
                print(f"📊 Banco: {db_name}, Usuário: {user}")
            
            return config['url']
            
        except Exception as e:
            print(f"❌ Erro: {e}")
    
    return None

if __name__ == "__main__":
    working_url = test_cloud_connection()
    if working_url:
        print(f"\n🎉 CONEXÃO FUNCIONANDO!")
        print(f"URL: {working_url}")
    else:
        print(f"\n❌ NENHUMA CONFIGURAÇÃO FUNCIONOU")
        print("Verifique as credenciais e configurações do banco na nuvem.")
