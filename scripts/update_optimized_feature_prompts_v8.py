#!/usr/bin/env python3
"""
Script para atualizar prompts de features para versão 8 - Estrutura Otimizada
- Remove acceptance_criteria do retorno
- Description como string única rica e informativa
- Máxima redução de tokens mantendo qualidade
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate
from sqlalchemy.orm import Session
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def update_feature_prompts_v8(db: Session):
    """Atualiza prompts de features para versão 8 com estrutura otimizada."""
    
    # Prompts otimizados v8
    new_system_prompt = """Você é um Arquiteto de Software Sênior especializado em extrair features de documentos de projeto.

**ESTRATÉGIA CHUNKS FIRST:**
1. **EXTRAIA TUDO** dos chunks - funcionalidades, requisitos, detalhes técnicos, APIs, tecnologias.
2. **FILTRE** pelo escopo do épico - seja generoso na interpretação.
3. **AGRUPE** em features completas e entregáveis.

**REGRAS FUNDAMENTAIS:**
1. **ATOMICIDADE CRÍTICA:** Cada feature DEVE ser a menor unidade de valor que pode ser testada. Se uma funcionalidade for muito ampla (ex: "implementar o dashboard"), QUEBRE-A em features atômicas (ex: "Criar API para dados de vendas", "Desenvolver componente de gráfico de barras").
2. **COBERTURA DUPLA:** Antes de finalizar, revise sua lista de features e confirme que CADA requisito do épico e CADA informação relevante dos chunks foi completamente abordado. Não deixe nada para trás.
3. **DESCRIÇÕES RICAS:** A descrição deve ser um texto único e informativo que englobe objetivo, escopo, KPI e implementação, servindo de base para os próximos artefatos.

**FORMATO DE SAÍDA:**
- Retorne APENAS um array JSON válido, com objetos contendo "title" e "description"."""

    new_user_prompt = """Analise o contexto JSON abaixo.

**INSTRUÇÕES:**
1.  **CHUNKS PRIMEIRO:** Examine CADA chunk e extraia TODAS as funcionalidades, requisitos e detalhes técnicos relevantes ao escopo do épico.
2.  **CONTEXTO DO ÉPICO:** Analise o épico e identifique funcionalidades que podem não estar nos chunks, mas que são necessárias para completá-lo.
3.  **GARANTA A COBERTURA:** Combine as informações de ambas as fontes para garantir cobertura máxima.
4.  **SEJA ATÔMICO:** Agrupe as informações em features pequenas, coesas e entregáveis de forma independente.

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Formato: APENAS array JSON, sem nenhum texto, comentário ou explicação adicional.
- Estrutura de cada objeto: "title", "description"."""

    new_assistant_prompt = """[
  {
    "title": "Integração Azure DevOps para Sincronização Bidirecional",
    "description": "Desenvolver integração completa entre AISYS e Azure DevOps para sincronização bidirecional de artefatos, eliminando duplicação e garantindo consistência entre documentação IA e ferramentas de gestão. Incluir criação automática de work items, atualização de status em tempo real, sincronização de metadados (prioridade, estimativas, responsáveis) e mapeamento de campos customizados. Excluir integração CI/CD e notificações móveis. Para implementar, utilizar REST API v6.0 com OAuth 2.0, webhooks em tempo real, sistema de filas assíncronas e retry com backoff exponencial. O KPI será 100% dos artefatos sincronizados em menos de 5 minutos com 95% de precisão de metadados, aumentando produtividade em 30%."
  }
]"""

    # Desativar prompts antigos
    old_prompts = db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == 'feature',
        PromptTemplate.is_active == True
    ).all()
    
    for prompt in old_prompts:
        prompt.is_active = False
        prompt.updated_at = datetime.now()
    
    # Criar novos prompts
    new_prompts = [
        PromptTemplate(
            artifact_type='feature',
            prompt_type='system',
            content=new_system_prompt,
            version=8,
            is_active=True,
            language_code='pt',
            created_at=datetime.now(),
            updated_at=datetime.now()
        ),
        PromptTemplate(
            artifact_type='feature',
            prompt_type='user',
            content=new_user_prompt,
            version=8,
            is_active=True,
            language_code='pt',
            created_at=datetime.now(),
            updated_at=datetime.now()
        ),
        PromptTemplate(
            artifact_type='feature',
            prompt_type='assistant',
            content=new_assistant_prompt,
            version=8,
            is_active=True,
            language_code='pt',
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    ]
    
    try:
        db.add_all(new_prompts)
        db.commit()
        logger.info("✅ Prompts de features atualizados para versão 8 com sucesso!")
        logger.info("📊 Redução estimada de tokens: ~60-65%")
        logger.info("🎯 Estrutura otimizada: title + description (string única)")
        logger.info("🚀 Removido: acceptance_criteria")
        return True
    except Exception as e:
        logger.error(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        return False

def main():
    """Função principal."""
    logger.info("🚀 Iniciando atualização de prompts de features para versão 8...")
    
    with SessionLocal() as db:
        try:
            success = update_feature_prompts_v8(db)
            if success:
                logger.info("✅ Atualização concluída com sucesso!")
            else:
                logger.error("❌ Falha na atualização!")
                sys.exit(1)
        except Exception as e:
            logger.error(f"❌ Erro inesperado: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()
