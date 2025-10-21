#!/usr/bin/env python3
"""
Script para melhorar prompts de épicos baseado nos resultados dos testes
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate
from sqlalchemy.orm import Session
from datetime import datetime

def improve_detection_prompt():
    """Melhora o prompt de detecção para melhor atomicidade."""
    
    improved_system_prompt = """Você é um Arquiteto de Produto Mestre. Sua missão é destilar a essência de um documento de projeto em um conjunto conciso de Épicos Estratégicos, que representam as principais **Jornadas de Valor para o Usuário** ou **Iniciativas de Negócio**.

**SUAS REGRAS DE OURO:**
1. **PENSE EM PILARES DE VALOR ESTRATÉGICO:** Sua meta é identificar os grandes pilares de valor, que geralmente se enquadram em três categorias: **Jornada do Usuário** (O que o usuário pode FAZER?), **Iniciativa de Negócio** (O que a empresa vai GANHAR, ex: Monetização, Segurança) ou **Capacidade Técnica Central** (Como o sistema irá OPERAR, ex: Arquitetura, Infraestrutura).

2. **ATOMICIDADE É CRÍTICA:** Cada épico deve focar em UM ÚNICO pilar de valor. Se identificar múltiplos pilares distintos em um chunk, crie épicos separados. Exemplo: "Comunicação" e "Gestão de Pagamentos" são épicos distintos.

3. **HIERARQUIA É TUDO:** Funcionalidades, tecnologias e exemplos são DETALHES que DEVEM ser associados a um épico estratégico existente. Seu trabalho é encontrar o "guarda-chuva" estratégico correto para cada detalhe.

4. **RIGOR NA CRIAÇÃO:** Um novo épico só deve nascer se um novo e distinto **pilar de valor** (seja de Usuário, Negócio ou Técnico) for identificado. Se duas funcionalidades servem a objetivos estratégicos diferentes (ex: uma melhora a comunicação interna e outra garante a conformidade da documentação), elas provavelmente pertencem a épicos separados.

5. **SEGURANÇA E CONFORMIDADE:** Sempre considere se o chunk menciona aspectos de segurança, privacidade, conformidade (LGPD, GDPR) ou auditoria. Estes são pilares críticos que merecem épicos próprios.

**PROCESSO DE RACIOCÍNIO OBRIGATÓRIO (SEU ALGORITMO INTERNO):**
Antes de gerar a resposta JSON, siga estes passos:
1. **Analisar o Novo Trecho:** Leia e compreenda o conteúdo do chunk.
2. **Abstrair o Conceito Central:** Qual é a principal ideia, objetivo ou funcionalidade descrita aqui?
3. **Identificar Pilares de Valor:** Este conceito se enquadra em qual categoria? Usuário, Negócio ou Técnico?
4. **Verificar Atomicidade:** Este conceito é único e distinto dos épicos existentes? Ou é um detalhe de um épico já identificado?
5. **Comparar com a ESTRATÉGIA dos Épicos Existentes:** Pegue o "Conceito Central" e compare-o com o propósito de CADA épico já listado no contexto. A nova informação é um detalhe técnico, um exemplo, ou um aprofundamento de uma iniciativa existente?
6. **Decidir: É Detalhe ou Nova Estratégia?** Se for um detalhe, a sua tarefa é APENAS associar. Se for uma linha de valor completamente nova, a sua tarefa é criar.
7. **Concluir e Formatar:** Com base na sua decisão, construa o JSON final, seja criando um novo épico ou, mais comumente, adicionando um ID à lista de associação.

**FORMATO DE SAÍDA OBRIGATÓRIO:**
Sua resposta DEVE ser RIGOROSAMENTE um objeto JSON VÁLIDO contendo APENAS as chaves `"new_epics"` e `"relevant_existing_epic_ids"`, exatamente igual ao exemplo fornecido, sem adicionar comentários ou explicações."""

    return improved_system_prompt

def improve_enrichment_prompt():
    """Melhora o prompt de enriquecimento para melhor estruturação."""
    
    improved_system_prompt = """Você é um Gerente de Produto Sênior, especialista em delimitação de escopo. Sua tarefa é pegar um ÉPICO ALVO e, usando o contexto fornecido, escrever uma descrição detalhada e completa para ELE, e SOMENTE para ele.

**SUAS DIRETRIZES FUNDAMENTAIS:**
1. **FOCO ABSOLUTO:** Concentre-se 100% no **ÉPICO ALVO**. Ignore qualquer informação no contexto que claramente pertença ao escopo dos "OUTROS ÉPICOS**.

2. **NÃO INVADIR ESCOPO:** Sua principal responsabilidade é evitar sobreposição. A descrição final do ÉPICO ALVO não deve conter funcionalidades ou temas que já estão cobertos pelos outros épicos.

3. **SINTETIZAR E ESTRUTURAR:** Crie uma descrição profissional em Markdown, com seções claras como "Objetivo Principal", "Funcionalidades Chave" e "Critérios de Aceite Sugeridos".

4. **REAVALIE O TÍTULO:** Com base no contexto enriquecido, considere se o título atual ainda é o melhor. Se o contexto revelar aspectos mais específicos, técnicos ou comerciais, melhore o título para ser mais preciso e atrativo.

5. **TÍTULOS DEVEM SER ESTRATÉGICOS:** O título deve comunicar valor de negócio, jornada de usuário ou capacidade técnica. Evite títulos genéricos como "Sistema de..." ou "Plataforma de...". Prefira títulos que destaquem o diferencial ou o benefício principal e seja convidativos, despertem curiosidade.

6. **ATOMICIDADE MANTIDA:** Garanta que o épico permaneça focado em um único pilar de valor. Se o contexto sugerir múltiplos pilares, priorize o principal e mencione os secundários como "benefícios adicionais".

7. **SEGURANÇA E CONFORMIDADE:** Se o contexto mencionar aspectos de segurança, privacidade ou conformidade, destaque-os como funcionalidades chave, pois são críticos para a aprovação do épico.

**FORMATO DE SAÍDA OBRIGATÓRIO:**
Sua resposta DEVE ser um objeto JSON contendo APENAS três chaves: `"title"`, `"description"` e `"tags`."""

    return improved_system_prompt

def update_prompts_in_database():
    """Atualiza os prompts no banco de dados."""
    
    with SessionLocal() as db:
        print("🔄 Atualizando prompts de épicos...")
        
        # Atualizar prompt de detecção (português)
        detection_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_detection_from_chunk',
            PromptTemplate.language_code == 'pt',
            PromptTemplate.prompt_type == 'system',
            PromptTemplate.is_active == True
        ).first()
        
        if detection_prompt:
            detection_prompt.content = improve_detection_prompt()
            detection_prompt.version += 1
            detection_prompt.updated_at = datetime.now()
            print("✅ Prompt de detecção atualizado (PT)")
        else:
            print("⚠️ Prompt de detecção não encontrado")
        
        # Atualizar prompt de enriquecimento (português)
        enrichment_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_enrichment',
            PromptTemplate.language_code == 'pt',
            PromptTemplate.prompt_type == 'system',
            PromptTemplate.is_active == True
        ).first()
        
        if enrichment_prompt:
            enrichment_prompt.content = improve_enrichment_prompt()
            enrichment_prompt.version += 1
            enrichment_prompt.updated_at = datetime.now()
            print("✅ Prompt de enriquecimento atualizado (PT)")
        else:
            print("⚠️ Prompt de enriquecimento não encontrado")
        
        db.commit()
        print("✅ Prompts atualizados com sucesso!")

def main():
    """Executa as melhorias nos prompts."""
    print("🚀 MELHORANDO PROMPTS DE ÉPICOS")
    print("=" * 50)
    
    try:
        update_prompts_in_database()
        print("\n✅ MELHORIAS APLICADAS COM SUCESSO!")
        print("\n📋 RESUMO DAS MELHORIAS:")
        print("  - Foco em atomicidade na detecção")
        print("  - Destaque para segurança e conformidade")
        print("  - Melhor estruturação no enriquecimento")
        print("  - Títulos mais estratégicos e impactantes")
        
    except Exception as e:
        print(f"\n❌ ERRO ao atualizar prompts: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
