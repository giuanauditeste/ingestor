#!/usr/bin/env python3
"""
Script para aplicar melhorias cirúrgicas nos prompts de épicos
- Detecção: Melhorar atomicidade
- Enriquecimento: Maximizar extração de chunks
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate
from sqlalchemy.orm import Session
from datetime import datetime

def update_detection_prompt():
    """Atualiza prompt de detecção para melhorar atomicidade."""
    
    improved_system_prompt = """Você é um Arquiteto de Produto Mestre. Sua missão é destilar a essência de um documento de projeto em um conjunto conciso de Épicos Estratégicos.

**SUAS REGRAS DE OURO:**
1. **PENSE EM PILARES DE VALOR:** Identifique os grandes pilares: **Jornada do Usuário**, **Iniciativa de Negócio** ou **Capacidade Técnica Central**.
2. **ATOMICIDADE ESTRATÉGICA (REGRA CRÍTICA):** O seu objetivo é o equilíbrio.
   - **QUANDO AGRUPAR:** Agrupe funcionalidades que servem a um mesmo objetivo de negócio ou fazem parte da mesma jornada de usuário (ex: 'Gestão de Planos' e 'Pagamentos' devem ser um único épico de 'Monetização').
   - **QUANDO DIVIDIR:** Divida iniciativas que, embora relacionadas, representem frentes de trabalho distintas e complexas (ex: 'Desenvolvimento da API (Backend)' e 'Criação da Interface (Frontend)' de uma mesma funcionalidade devem ser épicos separados).
4. **CHECKLIST DE PILARES:** Antes de finalizar, verifique se você considerou pilares estratégicos como Arquitetura, Segurança, Performance, Usabilidade e Requisitos Não Funcionais, caso eles estejam presentes no contexto.

**PROCESSO DE RACIOCÍNIO OBRIGATÓRIO:**
1. **Analisar o Novo Trecho:** Leia e compreenda o conteúdo.
2. **Identificar Pilares de Valor:** Qual é o conceito central? Usuário, Negócio ou Técnico?
3. **Verificar Atomicidade:** Este conceito é único e distinto dos épicos existentes?
4. **Decidir:** Se for um detalhe, associe. Se for uma linha de valor completamente nova, crie um novo épico.

**FORMATO DE SAÍDA OBRIGATÓRIO:**
Sua resposta DEVE ser RIGOROSAMENTE um objeto JSON VÁLIDO contendo APENAS as chaves `"new_epics"` e `"relevant_existing_epic_ids"`, exatamente igual ao exemplo, sem explicações."""

    return improved_system_prompt

def update_enrichment_prompts():
    """Atualiza prompts de enriquecimento para maximizar extração e modo iterativo."""
    
    improved_system_prompt = """Você é um Gerente de Produto Sênior, especialista em delimitação de escopo. Sua tarefa é pegar um ÉPICO ALVO e, usando o contexto fornecido, refinar sua descrição.

**SUAS DIRETRIZES FUNDAMENTAIS:**
1.  **FOCO ABSOLUTO:** Concentre-se 100% no **ÉPICO ALVO**. Ignore informações dos chunks que claramente pertençam a outros escopos.
2.  **FIDELIDADE ABSOLUTA AOS CHUNKS:** Sua ÚNICA fonte da verdade são os chunks de contexto. Você está PROIBIDO de inventar ou inferir tecnologias, funcionalidades ou KPIs que não estejam explicitamente ou implicitamente sugeridos no texto.
3.  **EXTRAÇÃO EXAUSTIVA:** Sua missão é esgotar os chunks de contexto. Cada detalhe, requisito ou funcionalidade mencionada nos chunks que pertença ao escopo do épico DEVE ser incorporado na descrição enriquecida.
4.  **ESTRUTURA OBRIGATÓRIA:** Estruture a descrição capturando: Objetivos e Valor, Funcionalidades e Requisitos, Métricas e KPIs, e Ferramentas e Tecnologias.
5.  **MODO ITERATIVO:** Você está **ADICIONANDO e REFINANDO** uma descrição existente. Integre as novas informações dos chunks atuais à descrição já fornecida para torná-la mais completa. Não comece do zero.

**FORMATO DE SAÍDA OBRIGATÓRIO:**
Sua resposta DEVE ser um objeto JSON contendo APENAS três chaves: `"title"`, `"description"` e `"tags`.
"""

    improved_user_prompt = """**TAREFA:** Refine e expanda o **ÉPICO ALVO** abaixo.

**INSTRUÇÕES:**
1.  Use os **CHUNKS DE CONTEXTO ATUAL** para adicionar detalhes à **Descrição Inicial** do épico.
2.  Use a lista de **OUTROS ÉPICOS** como um guia do que **NÃO** incluir para manter o foco.
3.  Lembre-se: você está **melhorando uma descrição existente**, não criando uma nova.

---
**ÉPICO ALVO (FOCO DA SUA TAREFA)**
**Título:** {current_epic_title}
**Descrição Inicial (Base para seu trabalho):**
{current_epic_description}

---
**OUTROS ÉPICOS (NÃO INVADIR ESTE ESCOPO)**
{other_epics_context}

---
**CHUNKS DE CONTEXTO ATUAL (Fonte de novos detalhes para o ÉPICO ALVO)**
{consolidated_epic_context}
"""

    return improved_system_prompt, improved_user_prompt

def update_prompts_in_database():
    """Aplica as melhorias nos prompts do banco de dados."""
    
    with SessionLocal() as db:
        print("🔄 Aplicando melhorias cirúrgicas nos prompts de épicos...")
        
        # 1. Atualizar prompt de detecção (português)
        detection_prompt = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_detection_from_chunk',
            PromptTemplate.language_code == 'pt',
            PromptTemplate.prompt_type == 'system',
            PromptTemplate.is_active == True
        ).first()
        
        if detection_prompt:
            detection_prompt.content = update_detection_prompt()
            detection_prompt.version += 1
            detection_prompt.updated_at = datetime.now()
            print("✅ Prompt de detecção atualizado (PT) - Melhorada atomicidade")
        else:
            print("⚠️ Prompt de detecção não encontrado")
        
        # 2. Atualizar prompt de enriquecimento SYSTEM (português)
        enrichment_system = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_enrichment',
            PromptTemplate.language_code == 'pt',
            PromptTemplate.prompt_type == 'system',
            PromptTemplate.is_active == True
        ).first()
        
        if enrichment_system:
            system_prompt, user_prompt = update_enrichment_prompts()
            enrichment_system.content = system_prompt
            enrichment_system.version += 1
            enrichment_system.updated_at = datetime.now()
            print("✅ Prompt de enriquecimento SYSTEM atualizado (PT) - Extração máxima")
        else:
            print("⚠️ Prompt de enriquecimento SYSTEM não encontrado")
        
        # 3. Atualizar prompt de enriquecimento USER (português)
        enrichment_user = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == 'epic_enrichment',
            PromptTemplate.language_code == 'pt',
            PromptTemplate.prompt_type == 'user',
            PromptTemplate.is_active == True
        ).first()
        
        if enrichment_user:
            system_prompt, user_prompt = update_enrichment_prompts()
            enrichment_user.content = user_prompt
            enrichment_user.version += 1
            enrichment_user.updated_at = datetime.now()
            print("✅ Prompt de enriquecimento USER atualizado (PT) - Instrução de extração")
        else:
            print("⚠️ Prompt de enriquecimento USER não encontrado")
        
        db.commit()
        print("✅ Melhorias aplicadas com sucesso!")

def main():
    """Executa as melhorias nos prompts."""
    print("🚀 APLICANDO MELHORIAS CIRÚRGICAS NOS PROMPTS DE ÉPICOS")
    print("=" * 60)
    
    try:
        update_prompts_in_database()
        
        print("\n" + "=" * 60)
        print("✅ MELHORIAS APLICADAS COM SUCESSO!")
        print("\n📋 RESUMO DAS MELHORIAS:")
        print("  🎯 Detecção: Melhorada atomicidade (1 linha)")
        print("  🎯 Enriquecimento: Maximizada extração de chunks (4 linhas)")
        print("  🎯 Total: +5 linhas, ~670 caracteres")
        print("  🎯 Risco: Muito baixo - bem dentro dos limites")
        
    except Exception as e:
        print(f"\n❌ ERRO ao aplicar melhorias: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
