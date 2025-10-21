#!/usr/bin/env python3
"""
Script para corrigir os templates de prompts removendo chaves duplas.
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

def fix_prompt_templates_final():
    """Corrige os templates de prompts removendo chaves duplas que causam problemas com .format()."""
    
    print("🔧 CORRIGINDO TEMPLATES DE PROMPTS - VERSÃO FINAL")
    print("=" * 60)
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            
            # Corrigir template em português - usar chaves simples
            print("📊 Corrigindo template em português...")
            conn.execute(text("""
                UPDATE prompt_templates 
                SET content = 'Analise o seguinte texto e identifique épicos de software. Retorne apenas um JSON válido com a estrutura: {epics: [{title: "Título do Épico", description: "Descrição detalhada", tags: ["tag1", "tag2"]}]}

Texto para análise:
{chunk_text}'
                WHERE artifact_type = 'epic_detection_from_chunk' 
                AND prompt_type = 'user' 
                AND language_code = 'pt'
            """))
            
            # Corrigir template em inglês - usar chaves simples
            print("📊 Corrigindo template em inglês...")
            conn.execute(text("""
                UPDATE prompt_templates 
                SET content = 'Analyze the following text and identify software epics. Return only a valid JSON with the structure: {epics: [{title: "Epic Title", description: "Detailed description", tags: ["tag1", "tag2"]}]}

Text to analyze:
{chunk_text}'
                WHERE artifact_type = 'epic_detection_from_chunk' 
                AND prompt_type = 'user' 
                AND language_code = 'en'
            """))
            
            conn.commit()
            print("✅ Templates corrigidos - chaves duplas removidas")
            
            # Verificar se funcionou
            result = conn.execute(text("""
                SELECT language_code, prompt_type, LENGTH(content) as content_length
                FROM prompt_templates 
                WHERE artifact_type = 'epic_detection_from_chunk'
                ORDER BY language_code, prompt_type
            """))
            
            prompts = result.fetchall()
            print("\n📋 Templates após correção:")
            for prompt in prompts:
                print(f"   - {prompt[0]} ({prompt[1]}) - Tamanho: {prompt[2]} chars")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao corrigir templates: {e}")
        return False

if __name__ == "__main__":
    success = fix_prompt_templates_final()
    if success:
        print("\n🎉 TEMPLATES CORRIGIDOS COM SUCESSO!")
        print("✅ Prompts prontos para uso")
    else:
        print("\n❌ FALHA NA CORREÇÃO DOS TEMPLATES")
    
    sys.exit(0 if success else 1)
