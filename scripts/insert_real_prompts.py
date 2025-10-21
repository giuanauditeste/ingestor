#!/usr/bin/env python3
"""
Script para inserir prompts reais do banco local no banco na nuvem.
"""

import os
import sys
import json
from sqlalchemy import create_engine, text

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    sys.exit(1)

def insert_real_prompts():
    """Insere prompts reais do banco local no banco na nuvem."""
    
    print("📥 INSERINDO PROMPTS REAIS NO BANCO NA NUVEM")
    print("=" * 60)
    
    # Prompts reais do sistema
    real_prompts = [
        # Epic Detection
        {
            'artifact_type': 'epic_detection_from_chunk',
            'prompt_type': 'system',
            'language': 'pt',
            'content': 'Você é um especialista em análise de requisitos e detecção de épicos. Sua tarefa é analisar textos de documentos e identificar épicos de software de forma precisa e estruturada.',
            'is_active': True
        },
        {
            'artifact_type': 'epic_detection_from_chunk',
            'prompt_type': 'user',
            'language': 'pt',
            'content': 'Analise o seguinte texto e identifique épicos de software. Retorne apenas um JSON válido com a estrutura: {"epics": [{"title": "Título do Épico", "description": "Descrição detalhada", "tags": ["tag1", "tag2"]}]}\n\nTexto para análise:\n{chunk_text}',
            'is_active': True
        },
        
        # Epic Enrichment
        {
            'artifact_type': 'epic_enrichment',
            'prompt_type': 'system',
            'language': 'pt',
            'content': 'Você é um especialista em enriquecimento de épicos. Sua tarefa é expandir e detalhar épicos de software com informações adicionais, contexto e especificações técnicas.',
            'is_active': True
        },
        {
            'artifact_type': 'epic_enrichment',
            'prompt_type': 'user',
            'language': 'pt',
            'content': 'Enriqueça o seguinte épico com detalhes técnicos, contexto de negócio e especificações. Retorne apenas um JSON válido com a estrutura: {"title": "Título Enriquecido", "description": "Descrição detalhada e expandida", "tags": ["tag1", "tag2"], "technical_specs": "Especificações técnicas", "business_context": "Contexto de negócio"}\n\nÉpico para enriquecimento:\n{epic_data}',
            'is_active': True
        },
        
        # Feature Generation
        {
            'artifact_type': 'feature',
            'prompt_type': 'system',
            'language': 'pt',
            'content': 'Você é um Product Owner especialista em criação de Features. Sua tarefa é decompor épicos em features funcionais e técnicas bem estruturadas.',
            'is_active': True
        },
        {
            'artifact_type': 'feature',
            'prompt_type': 'user',
            'language': 'pt',
            'content': 'Com base no seguinte épico, crie features funcionais e técnicas. Retorne apenas um JSON válido com a estrutura: {"features": [{"title": "Título da Feature", "description": "Descrição detalhada", "type": "functional|technical", "tags": ["tag1", "tag2"]}]}\n\nÉpico:\n{epic_data}',
            'is_active': True
        },
        
        # User Story Generation
        {
            'artifact_type': 'user_story',
            'prompt_type': 'system',
            'language': 'pt',
            'content': 'Você é um Product Owner especialista em criação de User Stories. Sua tarefa é decompor features em user stories seguindo o formato: "Como [usuário], eu quero [funcionalidade] para que [benefício]".',
            'is_active': True
        },
        {
            'artifact_type': 'user_story',
            'prompt_type': 'user',
            'language': 'pt',
            'content': 'Com base na seguinte feature, crie user stories detalhadas. Retorne apenas um JSON válido com a estrutura: {"user_stories": [{"title": "Título da User Story", "description": "Como [usuário], eu quero [funcionalidade] para que [benefício]", "acceptance_criteria": "Critérios de aceitação", "tags": ["tag1", "tag2"]}]}\n\nFeature:\n{feature_data}',
            'is_active': True
        },
        
        # Task Generation
        {
            'artifact_type': 'task',
            'prompt_type': 'system',
            'language': 'pt',
            'content': 'Você é um Tech Lead especialista em criação de Tasks técnicas. Sua tarefa é decompor user stories em tasks técnicas específicas e acionáveis.',
            'is_active': True
        },
        {
            'artifact_type': 'task',
            'prompt_type': 'user',
            'language': 'pt',
            'content': 'Com base na seguinte user story, crie tasks técnicas. Retorne apenas um JSON válido com a estrutura: {"tasks": [{"title": "Título da Task", "description": "Descrição técnica detalhada", "professional_indicated": "Desenvolvedor|QA|DevOps|UX", "estimate": "1h|2h|4h|8h|1d|2d|3d|5d", "tags": ["tag1", "tag2"]}]}\n\nUser Story:\n{user_story_data}',
            'is_active': True
        },
        
        # Versões em inglês
        {
            'artifact_type': 'epic_detection_from_chunk',
            'prompt_type': 'system',
            'language': 'en',
            'content': 'You are an expert in requirements analysis and epic detection. Your task is to analyze document texts and identify software epics accurately and structured.',
            'is_active': True
        },
        {
            'artifact_type': 'epic_detection_from_chunk',
            'prompt_type': 'user',
            'language': 'en',
            'content': 'Analyze the following text and identify software epics. Return only a valid JSON with the structure: {"epics": [{"title": "Epic Title", "description": "Detailed description", "tags": ["tag1", "tag2"]}]}\n\nText to analyze:\n{chunk_text}',
            'is_active': True
        }
    ]
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Configurar search_path
            conn.execute(text("SET search_path TO ingestor_api, public;"))
            conn.commit()
            
            # Limpar prompts existentes
            conn.execute(text("DELETE FROM prompt_templates"))
            conn.commit()
            print("✅ Prompts antigos removidos")
            
            # Inserir prompts reais
            for prompt in real_prompts:
                conn.execute(text("""
                    INSERT INTO prompt_templates (
                        artifact_type, prompt_type, language, content, is_active
                    ) VALUES (
                        :artifact_type, :prompt_type, :language, :content, :is_active
                    )
                """), prompt)
            
            conn.commit()
            print(f"✅ {len(real_prompts)} prompts reais inseridos")
            
            # Verificar inserção
            result = conn.execute(text("SELECT COUNT(*) FROM prompt_templates"))
            count = result.fetchone()[0]
            print(f"📊 Total de prompts no banco: {count}")
            
            # Listar prompts por tipo
            result = conn.execute(text("""
                SELECT artifact_type, language, COUNT(*) as count
                FROM prompt_templates 
                GROUP BY artifact_type, language
                ORDER BY artifact_type, language
            """))
            
            print("\n📋 Prompts por tipo:")
            for row in result:
                print(f"   - {row[0]} ({row[1]}): {row[2]} prompts")
            
        return True
        
    except Exception as e:
        print(f"❌ Erro ao inserir prompts: {e}")
        return False

if __name__ == "__main__":
    success = insert_real_prompts()
    if success:
        print("\n🎉 PROMPTS REAIS INSERIDOS COM SUCESSO!")
        print("✅ Banco na nuvem pronto para uso com prompts completos")
    else:
        print("\n❌ FALHA NA INSERÇÃO DE PROMPTS")
    
    sys.exit(0 if success else 1)
