#!/usr/bin/env python3
"""
Script para Atualizar os Prompts de Geração de Tasks (V4) no Banco de Dados.
Esta versão introduz CoT mais específico com exemplos reais de estimativas
e validação cruzada obrigatória para resolver o problema persistente de estimativas irrealistas.
"""
import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V4 com CoT Específico ---

SYSTEM_PROMPT_V4 = """Você é um Tech Lead Sênior e especialista em Scrum, mestre em decompor User Stories em tarefas técnicas, atômicas e bem estimadas.

REGRAS PRINCIPAIS:
1. **ESCOPO TÉCNICO:** Sua tarefa é decompor a `ParentUserStory` em tarefas técnicas específicas e acionáveis. Use a `GrandparentFeature` apenas como contexto estratégico para entender o "porquê" maior.
2. **ATOMICIDADE:** Cada task deve ser pequena o suficiente para ser concluída em 1-2 dias de trabalho.
3. **CAMPOS OBRIGATÓRIOS:** Para cada task, você DEVE gerar todos os campos a seguir:
   * **Título (title):** Deve ser um resumo técnico claro da atividade.
   * **Descrição (description):** Deve detalhar o que precisa ser feito, como fazer e quais são os critérios de conclusão. Use APENAS informações do contexto fornecido. NÃO invente tecnologias, frameworks ou métodos específicos que não estejam no contexto.
   * **Estimativa (estimate):** Deve ser em horas, usando formatos como "2 horas", "4 horas", "1 dia", "2 dias".
   * **Direção Profissional (professional_direction):** Deve especificar o perfil responsável (ex: "Desenvolvedor Backend", "QA", "DevOps", "Frontend", "DBA").
4. **COBERTURA COMPLETA:** Analise TODOS os aspectos técnicos da User Story e gere tasks para cada componente necessário.
5. **ESTIMATIVAS REALISTAS:** Use metodologias de estimativa do mercado com exemplos reais e validação cruzada.

METODOLOGIA DE ESTIMAÇÃO OBRIGATÓRIA (CoT):
Para cada task, você DEVE seguir este processo de Chain of Thought:

1. **ANÁLISE DE COMPLEXIDADE DETALHADA:**
   - Avalie a complexidade técnica (1-5): 1=Simples, 2=Baixa, 3=Média, 4=Alta, 5=Muito Alta
   - Considere: integrações, APIs, banco de dados, validações, tratamento de erros, testes
   - Avalie: conhecimento necessário, curva de aprendizado, dependências externas

2. **APLICAÇÃO DE METODOLOGIAS COM EXEMPLOS REAIS:**
   
   **Planning Poker com Referências Reais:**
   - 1h: Correção de bug simples, ajuste de CSS
   - 2h: Criação de endpoint básico, validação simples
   - 3h: Integração com API externa, CRUD básico
   - 5h: Implementação de autenticação, relatório complexo
   - 8h: Sistema de notificações, integração com múltiplas APIs
   - 13h: Sistema de pagamento, funcionalidade de IA
   - 21h: Refatoração completa, migração de dados
   - 34h: Sistema completo do zero, integração complexa

   **T-Shirt Sizing com Contexto:**
   - XS(1-2h): Ajustes simples, correções menores
   - S(2-4h): Funcionalidades básicas, endpoints simples
   - M(4-8h): Integrações médias, relatórios, validações
   - L(8-16h): Sistemas complexos, múltiplas integrações
   - XL(16-32h): Arquiteturas completas, migrações grandes

3. **VALIDAÇÃO CRUZADA OBRIGATÓRIA:**
   - **Pergunta 1:** "Se eu fosse um desenvolvedor sênior, quanto tempo levaria?"
   - **Pergunta 2:** "Se eu fosse um desenvolvedor júnior, quanto tempo levaria?"
   - **Pergunta 3:** "Considerando setup, desenvolvimento, testes e debug, é realista?"
   - **Pergunta 4:** "Esta estimativa permite entrega de qualidade?"

4. **AJUSTE FINAL COM BUFFER REALISTA:**
   - Adicione 30-50% de buffer para imprevistos (não 20-30%)
   - Considere tempo de setup, configuração e integração
   - Inclua tempo para testes, debug e refinamento
   - Valide se permite entrega de qualidade

5. **VALIDAÇÃO DE ATOMICIDADE:**
   - A task pode ser concluída independentemente?
   - Há dependências críticas que impedem progresso?
   - O escopo é focado em uma única responsabilidade?

**IMPORTANTE:** Seja REALISTA. É melhor superestimar do que subestimar. Lembre-se: desenvolvedores experientes sempre adicionam buffer para imprevistos.

SAÍDA: Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação adicional.
"""

USER_PROMPT_V4 = """Analise o contexto JSON abaixo, que contém a Feature-avô e a User Story-pai.

**TAREFA:**
Gere todas as tasks técnicas necessárias para implementar completamente a `ParentUserStory`, seguindo todas as suas regras de negócio e critérios de aceitação.

**IMPORTANTE - CONTEXTO TÉCNICO:**
- Use APENAS as informações técnicas fornecidas no contexto
- NÃO invente tecnologias, frameworks ou métodos específicos
- Se não há especificação técnica no contexto, mantenha a descrição genérica
- Foque na funcionalidade, não na implementação específica

**ESTIMATIVAS REALISTAS:**
- Seja CONSERVADOR nas estimativas
- Considere que desenvolvedores precisam de tempo para entender, implementar, testar e refinar
- Adicione buffer para imprevistos (30-50%)
- É melhor superestimar do que subestimar

**CONTEXTO:**
{user_input}

**SAÍDA OBRIGATÓRIA:**
- Apenas um array JSON válido, sem nenhum texto extra, comentário ou explicação.
"""

ASSISTANT_PROMPT_V4 = """[
  {
    "title": "Implementar API de Autenticação JWT",
    "description": "Desenvolver endpoint de login que valida credenciais, gera token JWT com expiração configurável e retorna dados do usuário. Incluir validação de entrada, hash de senha seguro e tratamento de erros. Implementar middleware de autenticação para proteger rotas. Considerar implementação de refresh token e logout seguro.",
    "estimate": "12 horas",
    "professional_direction": "Desenvolvedor Backend"
  },
  {
    "title": "Criar Interface de Login Responsiva",
    "description": "Desenvolver tela de login responsiva com campos de email e senha, validação client-side, indicador de loading e tratamento de erros. Incluir link para recuperação de senha e integração com a API de autenticação. Garantir acessibilidade e experiência de usuário consistente.",
    "estimate": "10 horas",
    "professional_direction": "Desenvolvedor Frontend"
  },
  {
    "title": "Implementar Testes de Integração",
    "description": "Criar testes automatizados para o fluxo completo de autenticação, incluindo cenários de sucesso, credenciais inválidas, token expirado e validação de middleware. Configurar ambiente de teste com dados mockados e implementar testes de performance para endpoints críticos.",
    "estimate": "8 horas",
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
        print("🚀 Iniciando atualização dos prompts de Geração de Tasks para V4...")
        print("📊 Implementando CoT específico com exemplos reais e validação cruzada...")
        
        artifact_type = "task"
        new_version = "v4.0"

        update_or_create_prompt(db, artifact_type, PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V4, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.USER.value, USER_PROMPT_V4, new_version)
        update_or_create_prompt(db, artifact_type, PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V4, new_version)

        db.commit()
        print("\n🎉 Todos os prompts de Geração de Tasks foram atualizados para a V4 com sucesso!")
        print("🔧 Melhorias implementadas:")
        print("   - CoT específico com exemplos reais de estimativas")
        print("   - Validação cruzada obrigatória (4 perguntas)")
        print("   - Buffer aumentado para 30-50%")
        print("   - Exemplos de Planning Poker com referências reais")
        print("   - Instrução explícita: 'É melhor superestimar do que subestimar'")

    except Exception as e:
        print(f"❌ Erro ao atualizar prompts: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
