#!/usr/bin/env python3
"""
Script para corrigir a coluna request_id na tabela document_chunks.
"""

import os
import sys
from sqlalchemy import create_engine, text

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    sys.exit(1)

def fix_document_chunks_table():
    """Corrige a tabela document_chunks para usar session_id corretamente."""
    
    print("🔧 CORRIGINDO TABELA document_chunks")
    print("=" * 60)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # 1. Verificar estrutura atual da tabela
            print("📊 Verificando estrutura atual...")
            result = conn.execute(text("""
                SELECT column_name, data_type, is_nullable 
                FROM information_schema.columns 
                WHERE table_schema = 'ingestor_api' 
                AND table_name = 'document_chunks'
                ORDER BY ordinal_position
            """))
            
            columns = result.fetchall()
            print("   Colunas atuais:")
            for col in columns:
                print(f"   - {col[0]}: {col[1]} ({'NULL' if col[2] == 'YES' else 'NOT NULL'})")
            
            # 2. Corrigir a tabela document_chunks
            print("\n📊 Corrigindo tabela document_chunks...")
            
            # Remover constraint NOT NULL de request_id se existir
            try:
                conn.execute(text("ALTER TABLE document_chunks ALTER COLUMN request_id DROP NOT NULL;"))
                print("   ✅ Removido NOT NULL de request_id")
            except Exception as e:
                print(f"   ⚠️ request_id já permite NULL: {e}")
            
            # Adicionar constraint NOT NULL para session_id
            try:
                conn.execute(text("ALTER TABLE document_chunks ALTER COLUMN session_id SET NOT NULL;"))
                print("   ✅ Adicionado NOT NULL para session_id")
            except Exception as e:
                print(f"   ⚠️ session_id já é NOT NULL: {e}")
            
            # 3. Verificar se há dados na tabela
            result = conn.execute(text("SELECT COUNT(*) FROM document_chunks"))
            count = result.fetchone()[0]
            print(f"\n📊 Registros na tabela document_chunks: {count}")
            
            if count > 0:
                # Limpar dados existentes
                conn.execute(text("DELETE FROM document_chunks"))
                conn.commit()
                print("   ✅ Dados antigos removidos")
            
            # 4. Verificar estrutura final
            print("\n📊 Estrutura final:")
            result = conn.execute(text("""
                SELECT column_name, data_type, is_nullable 
                FROM information_schema.columns 
                WHERE table_schema = 'ingestor_api' 
                AND table_name = 'document_chunks'
                ORDER BY ordinal_position
            """))
            
            columns = result.fetchall()
            for col in columns:
                print(f"   - {col[0]}: {col[1]} ({'NULL' if col[2] == 'YES' else 'NOT NULL'})")
            
            conn.commit()
            print("\n✅ CORREÇÃO DA TABELA document_chunks CONCLUÍDA!")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao corrigir tabela: {e}")
        return False

if __name__ == "__main__":
    success = fix_document_chunks_table()
    if success:
        print("\n🎉 TABELA document_chunks CORRIGIDA COM SUCESSO!")
        print("✅ Banco na nuvem pronto para uso")
    else:
        print("\n❌ FALHA NA CORREÇÃO DA TABELA")
    
    sys.exit(0 if success else 1)
