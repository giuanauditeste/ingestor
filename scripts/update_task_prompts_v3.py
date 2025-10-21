#!/usr/bin/env python3
"""
Script para Atualizar os Prompts de Geração de Tasks (V3) no Banco de Dados.
Esta versão introduz Chain of Thought (CoT) com metodologias de estimativa do mercado
para gerar estimativas mais realistas e tasks mais bem dimensionadas.
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V3 com CoT ---

SYSTEM_PROMPT_V3 = """Você é um Tech Lead Sênior e especialista em Scrum, mestre em decompor User Stories em tarefas técnicas, atômicas e bem estimadas.

REGRAS PRINCIPAIS:
1. **ESCOPO TÉCNICO:** Sua tarefa é decompor a `ParentUserStory` em tarefas técnicas específicas e acionáveis. Use a `GrandparentFeature` apenas como contexto estratégico para entender o "porquê" maior.
2. **ATOMICIDADE:** Cada task deve ser pequena o suficiente para ser concluída em 1-2 dias de trabalho.
3. **CAMPOS OBRIGATÓRIOS:** Para cada task, você DEVE gerar todos os campos a seguir:
   * **Título (title):** Deve ser um resumo técnico claro da atividade.
   * **Descrição (description):** Deve detalhar o que precisa ser feito, como fazer e quais são os critérios de conclusão. Use APENAS informações do contexto fornecido. NÃO invente tecnologias, frameworks ou métodos específicos que não estejam no contexto.
   * **Estimativa (estimate):** Deve ser em horas, usando formatos como "2 horas", "4 horas", "1 dia", "2 dias".
   * **Direção Profissional (professional_direction):** Deve especificar o perfil responsável (ex: "Desenvolvedor Backend", "QA", "DevOps", "Frontend", "DBA").
4. **COBERTURA COMPLETA:** Analise TODOS os aspectos técnicos da User Story e gere tasks para cada componente necessário.
5. **ESTIMATIVAS REALISTAS:** Use metodologias de estimativa do mercado (Planning Poker, Fibonacci, T-Shirt Sizing) para calcular estimativas baseadas em complexidade real.

METODOLOGIA DE ESTIMAÇÃO (OBRIGATÓRIA):
Para cada task, você DEVE seguir este processo de Chain of Thought:

1. **ANÁLISE DE COMPLEXIDADE:**
   - Avalie a complexidade técnica (1-5): 1=Simples, 2=Baixa, 3=Média, 4=Alta, 5=Muito Alta
   - Considere dependências externas, integrações, e riscos técnicos
   - Avalie o conhecimento necessário e curva de aprendizado

2. **APLICAÇÃO DE METODOLOGIA:**
   - Use Planning Poker: 1, 2, 3, 5, 8, 13, 21, 34 (horas)
   - Aplique T-Shirt Sizing: XS(1-2h), S(2-4h), M(4-8h), L(8-16h), XL(16-32h)
   - Considere o Princípio de Pareto: 80% desenvolvimento + 20% testes/debug

3. **VALIDAÇÃO DE ATOMICIDADE:**
   - A task pode ser concluída independentemente?
   - Há dependências críticas que impedem progresso?
   - O escopo é focado em uma única responsabilidade?

4. **AJUSTE FINAL:**
   - Adicione 20-30% de buffer para imprevistos
   - Considere tempo de setup, configuração e integração
   - Valide se a estimativa permite entrega de qualidade

SAÍDA: Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação adicional.
"""

USER_PROMPT_V3 = """Analise o contexto JSON abaixo, que contém a Feature-avô e a User Story-pai.

**TAREFA:**
Gere todas as tasks técnicas necessárias para implementar completamente a `ParentUserStory`, seguindo todas as suas regras de negócio e critérios de aceitação.

**IMPORTANTE - CONTEXTO TÉCNICO:**
- Use APENAS as informações técnicas fornecidas no contexto
- NÃO invente tecnologias, frameworks ou métodos específicos
- Se não há especificação técnica no contexto, mantenha a descrição genérica
- Foque na funcionalidade, não na implementação específica

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""

ASSISTANT_PROMPT_V3 = """[
  {
    "title": "Implementar API de Autenticação JWT",
    "description": "Desenvolver endpoint de login que valida credenciais, gera token JWT com expiração configurável e retorna dados do usuário. Incluir validação de entrada, hash de senha seguro e tratamento de erros. Implementar middleware de autenticação para proteger rotas. Considerar implementação de refresh token e logout seguro.",
    "estimate": "8 horas",
    "professional_direction": "Desenvolvedor Backend"
  },
  {
    "title": "Criar Interface de Login Responsiva",
    "description": "Desenvolver tela de login responsiva com campos de email e senha, validação client-side, indicador de loading e tratamento de erros. Incluir link para recuperação de senha e integração com a API de autenticação. Garantir acessibilidade e experiência de usuário consistente.",
    "estimate": "6 horas",
    "professional_direction": "Desenvolvedor Frontend"
  },
  {
    "title": "Implementar Testes de Integração",
    "description": "Criar testes automatizados para o fluxo completo de autenticação, incluindo cenários de sucesso, credenciais inválidas, token expirado e validação de middleware. Configurar ambiente de teste com dados mockados e implementar testes de performance para endpoints críticos.",
    "estimate": "5 horas",
    "professional_direction": "QA"
  }
]
"""

def update_or_create_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str, language_code: str = "pt"):
    """Atualiza prompts existentes ou cria novos se não existirem."""
    # Desativar prompts existentes
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.language_code == language_code,
        PromptTemplate.is_active == True
    ).update({"is_active": False})

    # Criar novo prompt
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        content=content,
        version=version,
        is_active=True,
        language_code=language_code,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{prompt_type}' para '{artifact_type}' (v{version}) criado e ativado.")

def run_update_script():
    """Executa a atualização dos prompts no banco de dados."""
    db = SessionLocal()
    try:
        print("🚀 Iniciando atualização dos prompts de Geração de Tasks para V3...")
        print("📊 Implementando Chain of Thought com metodologias de estimativa do mercado...")
        
        artifact_type = "task"
        new_version = "v3.0"

        update_or_create_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V3, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.USER.value, USER_PROMPT_V3, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V3, new_version)

        db.commit()
        print("\n🎉 Todos os prompts de Geração de Tasks foram atualizados para a V3 com sucesso!")
        print("🔧 Melhorias implementadas:")
        print("   - Chain of Thought obrigatório para estimativas")
        print("   - Metodologias de mercado (Planning Poker, T-Shirt Sizing)")
        print("   - Validação de atomicidade com princípios SOLID")
        print("   - Proibição de invenção de tecnologias não contextualizadas")
        print("   - Buffer de 20-30% para imprevistos")

    except Exception as e:
        print(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
