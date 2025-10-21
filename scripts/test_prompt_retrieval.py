#!/usr/bin/env python3
"""
Script para testar a busca de prompts no banco na nuvem.
"""

import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
    from app.utils.prompts import get_prompt_data_for_task
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    sys.exit(1)

def test_prompt_retrieval():
    """Testa a busca de prompts no banco na nuvem."""
    
    print("🧪 TESTANDO BUSCA DE PROMPTS NO BANCO NA NUVEM")
    print("=" * 60)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        
        with SessionLocal() as db:
            # Configurar search_path
            db.execute(text("SET search_path TO ingestor_api, public;"))
            db.commit()
            
            # Testar busca de prompts para detecção de épicos
            print("1️⃣ Testando busca de prompts para detecção de épicos...")
            
            # Testar com português
            prompt_data = get_prompt_data_for_task(
                db=db,
                template_artifact_type="epic_detection_from_chunk",
                language="português",
                format_args={}
            )
            
            if prompt_data:
                print("   ✅ Prompts encontrados para português")
                print(f"   📊 System: {len(prompt_data.get('system', ''))} chars")
                print(f"   📊 User: {len(prompt_data.get('user', ''))} chars")
            else:
                print("   ❌ Prompts NÃO encontrados para português")
            
            # Testar com inglês
            prompt_data = get_prompt_data_for_task(
                db=db,
                template_artifact_type="epic_detection_from_chunk",
                language="inglês",
                format_args={}
            )
            
            if prompt_data:
                print("   ✅ Prompts encontrados para inglês")
                print(f"   📊 System: {len(prompt_data.get('system', ''))} chars")
                print(f"   📊 User: {len(prompt_data.get('user', ''))} chars")
            else:
                print("   ❌ Prompts NÃO encontrados para inglês")
            
            # Verificar diretamente no banco
            print("\n2️⃣ Verificando prompts diretamente no banco...")
            
            result = db.execute(text("""
                SELECT artifact_type, prompt_type, language_code, is_active, 
                       LENGTH(content) as content_length
                FROM prompt_templates 
                WHERE artifact_type = 'epic_detection_from_chunk'
                ORDER BY language_code, prompt_type
            """))
            
            prompts = result.fetchall()
            print(f"   📊 Total de prompts para epic_detection_from_chunk: {len(prompts)}")
            
            for prompt in prompts:
                print(f"   - {prompt[0]} ({prompt[1]}) - {prompt[2]} - Ativo: {prompt[3]} - Tamanho: {prompt[4]} chars")
            
            # Testar busca manual
            print("\n3️⃣ Testando busca manual...")
            
            result = db.execute(text("""
                SELECT content 
                FROM prompt_templates 
                WHERE artifact_type = 'epic_detection_from_chunk'
                AND prompt_type = 'system'
                AND language_code = 'pt'
                AND is_active = true
            """))
            
            system_prompt = result.fetchone()
            if system_prompt:
                print("   ✅ System prompt encontrado manualmente")
                print(f"   📊 Tamanho: {len(system_prompt[0])} chars")
            else:
                print("   ❌ System prompt NÃO encontrado manualmente")
            
            result = db.execute(text("""
                SELECT content 
                FROM prompt_templates 
                WHERE artifact_type = 'epic_detection_from_chunk'
                AND prompt_type = 'user'
                AND language_code = 'pt'
                AND is_active = true
            """))
            
            user_prompt = result.fetchone()
            if user_prompt:
                print("   ✅ User prompt encontrado manualmente")
                print(f"   📊 Tamanho: {len(user_prompt[0])} chars")
            else:
                print("   ❌ User prompt NÃO encontrado manualmente")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro durante o teste: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_prompt_retrieval()
    if success:
        print("\n🎉 TESTE DE BUSCA DE PROMPTS CONCLUÍDO!")
    else:
        print("\n❌ TESTE DE BUSCA DE PROMPTS FALHOU")
    
    sys.exit(0 if success else 1)
