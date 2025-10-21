#!/usr/bin/env python3
"""
Script para testar a conexão com o banco na nuvem e verificar se está funcionando.
"""

import os
import sys
from sqlalchemy import create_engine, text

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
    from app.database import get_db
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    sys.exit(1)

def test_database_connection():
    """Testa a conexão com o banco na nuvem."""
    
    print("🔍 TESTANDO CONEXÃO COM BANCO NA NUVEM")
    print("=" * 60)
    
    try:
        # Teste direto com SQLAlchemy
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Teste básico
            result = conn.execute(text("SELECT 1 as test"))
            test_result = result.fetchone()[0]
            print(f"✅ Teste básico: {test_result}")
            
            # Verificar schema
            result = conn.execute(text("SELECT current_schema()"))
            current_schema = result.fetchone()[0]
            print(f"📊 Schema atual: {current_schema}")
            
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public"))
            conn.commit()
            
            result = conn.execute(text("SELECT current_schema()"))
            current_schema = result.fetchone()[0]
            print(f"📊 Schema após search_path: {current_schema}")
            
            # Verificar tabelas no schema ingestor_api
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ingestor_api'
                ORDER BY table_name
            """))
            tables = [row[0] for row in result.fetchall()]
            print(f"📊 Tabelas no schema ingestor_api: {len(tables)}")
            for table in tables:
                print(f"   - {table}")
            
            # Testar inserção
            test_data = {
                'request_id': 'test-cloud-' + str(int(time.time())),
                'parent': 1,
                'status': 'pending'
            }
            
            conn.execute(text("""
                INSERT INTO requests (request_id, parent, status)
                VALUES (:request_id, :parent, :status)
            """), test_data)
            conn.commit()
            print("✅ Teste de inserção bem-sucedido")
            
            # Limpar dados de teste
            conn.execute(text("DELETE FROM requests WHERE request_id LIKE 'test-cloud-%'"))
            conn.commit()
            print("✅ Dados de teste removidos")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        return False

def test_app_database():
    """Testa a conexão usando a função get_db da aplicação."""
    
    print("\n🔍 TESTANDO CONEXÃO VIA get_db()")
    print("=" * 60)
    
    try:
        db = next(get_db())
        
        # Teste básico
        result = db.execute(text("SELECT 1 as test"))
        test_result = result.fetchone()[0]
        print(f"✅ Teste básico via get_db: {test_result}")
        
        # Verificar schema
        result = db.execute(text("SELECT current_schema()"))
        current_schema = result.fetchone()[0]
        print(f"📊 Schema via get_db: {current_schema}")
        
        # Verificar tabelas
        result = db.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'ingestor_api'
            ORDER BY table_name
        """))
        tables = [row[0] for row in result.fetchall()]
        print(f"📊 Tabelas via get_db: {len(tables)}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro via get_db: {e}")
        return False

if __name__ == "__main__":
    import time
    
    # Teste 1: Conexão direta
    success1 = test_database_connection()
    
    # Teste 2: Conexão via get_db
    success2 = test_app_database()
    
    if success1 and success2:
        print("\n🎉 TODOS OS TESTES PASSARAM!")
        print("✅ Banco na nuvem funcionando corretamente")
    else:
        print("\n❌ ALGUNS TESTES FALHARAM")
        print("Verifique a configuração do banco")
    
    sys.exit(0 if (success1 and success2) else 1)
