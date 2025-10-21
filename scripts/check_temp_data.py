import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def check_temp_data():
    print("🔍 VERIFICANDO DADOS TEMPORÁRIOS NO BANCO DA NUVEM")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Verificar dados na tabela temporária
        temp_result = conn.execute(text("""
            SELECT session_id, temp_epic_title, temp_epic_description, 
                   associated_chunk_ids, created_at, processed_at, final_epic_id
            FROM ingestor_api.epic_consolidation_temp
            ORDER BY created_at DESC
            LIMIT 10
        """)).fetchall()
        
        print(f"📊 Registros temporários encontrados: {len(temp_result)}")
        
        if temp_result:
            print("\n📋 Últimos registros temporários:")
            for row in temp_result:
                print(f"\n   🔄 Session: {row.session_id}")
                print(f"   📝 Título: {row.temp_epic_title}")
                print(f"   📄 Descrição: {row.temp_epic_description[:100]}..." if row.temp_epic_description and len(row.temp_epic_description) > 100 else f"   📄 Descrição: {row.temp_epic_description}")
                print(f"   🔗 Chunks: {row.associated_chunk_ids}")
                print(f"   📅 Criado: {row.created_at}")
                print(f"   ✅ Processado: {row.processed_at}")
                print(f"   🎯 Epic Final ID: {row.final_epic_id}")
        else:
            print("❌ Nenhum registro temporário encontrado")
        
        # Verificar chunks
        chunks_result = conn.execute(text("""
            SELECT session_id, chunk_index, chunk_text_original, status, created_at
            FROM ingestor_api.document_chunks
            ORDER BY created_at DESC
            LIMIT 5
        """)).fetchall()
        
        print(f"\n📊 Chunks encontrados: {len(chunks_result)}")
        
        if chunks_result:
            print("\n📋 Últimos chunks:")
            for row in chunks_result:
                print(f"   📄 Session: {row.session_id} - Chunk {row.chunk_index} - Status: {row.status}")
                print(f"   📝 Texto: {row.chunk_text_original[:50]}..." if row.chunk_text_original and len(row.chunk_text_original) > 50 else f"   📝 Texto: {row.chunk_text_original}")
                print(f"   📅 Criado: {row.created_at}")
        
        # Verificar requests mais recentes
        requests_result = conn.execute(text("""
            SELECT request_id, status, task_type, error_message, created_at
            FROM ingestor_api.requests
            ORDER BY created_at DESC
            LIMIT 3
        """)).fetchall()
        
        print(f"\n📊 Requests recentes:")
        for row in requests_result:
            print(f"   🔄 {row.request_id} - {row.status} ({row.task_type})")
            if row.error_message:
                print(f"   ❌ Erro: {row.error_message}")
            print(f"   📅 Criado: {row.created_at}")
        
        print(f"\n🎉 VERIFICAÇÃO CONCLUÍDA!")
        
    except Exception as e:
        print(f"❌ Erro ao verificar dados temporários: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    check_temp_data()
