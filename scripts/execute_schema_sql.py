#!/usr/bin/env python3
"""
Script para executar o SQL de criação do schema diretamente via Python
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.core.config import settings

def execute_sql_file():
    """Executa o arquivo SQL de criação do schema"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            print("🚀 Executando script SQL de criação do schema...")
            
            # Ler o arquivo SQL
            sql_file_path = "scripts/create_ingestor_schema.sql"
            with open(sql_file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
            
            # Dividir em comandos individuais (separados por ;)
            commands = [cmd.strip() for cmd in sql_content.split(';') if cmd.strip()]
            
            for i, command in enumerate(commands):
                if command.upper().startswith('SELECT'):
                    # Para comandos SELECT, executar e mostrar resultado
                    try:
                        result = conn.execute(text(command))
                        rows = result.fetchall()
                        if rows:
                            print(f"📊 Resultado do comando {i+1}:")
                            for row in rows:
                                print(f"  • {row[0]}")
                    except Exception as e:
                        print(f"⚠️  Aviso no comando {i+1}: {e}")
                else:
                    # Para outros comandos, executar normalmente
                    try:
                        conn.execute(text(command))
                        conn.commit()
                        print(f"✅ Comando {i+1} executado")
                    except Exception as e:
                        print(f"⚠️  Aviso no comando {i+1}: {e}")
                        conn.rollback()
            
            print("\n🎉 Script SQL executado com sucesso!")
            
    except Exception as e:
        print(f"❌ Erro ao executar script SQL: {e}")
        raise
    finally:
        engine.dispose()

def verify_schema():
    """Verifica se o schema foi criado corretamente"""
    engine = create_engine(settings.DATABASE_URL)
    
    try:
        with engine.connect() as conn:
            # Verificar se o schema existe
            result = conn.execute(text("""
                SELECT schema_name 
                FROM information_schema.schemata 
                WHERE schema_name = 'ingestor_api';
            """))
            
            if result.fetchone():
                print("✅ Schema 'ingestor_api' existe")
            else:
                print("❌ Schema 'ingestor_api' não encontrado")
                return False
            
            # Verificar tabelas
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api' 
                ORDER BY table_name;
            """))
            
            tables = [row[0] for row in result.fetchall()]
            print(f"✅ {len(tables)} tabelas encontradas no schema:")
            for table in tables:
                print(f"  • {table}")
            
            return len(tables) > 0
            
    except Exception as e:
        print(f"❌ Erro na verificação: {e}")
        return False
    finally:
        engine.dispose()

def main():
    """Função principal"""
    print("🚀 Criando schema 'ingestor_api' via SQL...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Executar script SQL
        execute_sql_file()
        
        # Verificar se foi criado corretamente
        if verify_schema():
            print("\n🎉 Schema criado com sucesso!")
            print("\n📋 Próximos passos:")
            print("1. Execute o script de inserção de prompts")
            print("2. Configure a aplicação para usar o schema 'ingestor_api'")
        else:
            print("\n❌ Falha na verificação do schema")
            
    except Exception as e:
        print(f"\n❌ Erro durante a criação: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
