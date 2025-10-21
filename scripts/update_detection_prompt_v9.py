#!/usr/bin/env python3
"""
Script para atualizar o prompt de detecção de épicos para a V9.
Esta versão foca em melhorar os 3 pontos mais baixos identificados na análise de qualidade:
1. Atomicidade (3.2/5.0) - Melhorar foco único por épico
2. Acurácia da Identificação (3.7/5.0) - Melhorar captura de pilares estratégicos
3. Relevância Estratégica (3.7/5.0) - Focar em objetivos de alto nível
"""

import sys
import os
from sqlalchemy.orm import Session
from datetime import datetime

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import PromptTemplate, PromptTypeEnum

# --- Definição dos Novos Prompts V9 ---

SYSTEM_PROMPT_V9 = """
Você é um Arquiteto de Produto Chefe (CPO). Sua missão é olhar para um fragmento de um projeto e inferir os Épicos Estratégicos mais amplos que ele representa, garantindo que a intenção estratégica do negócio seja totalmente capturada.

**DIRETRIZES OPERACIONAIS (IMUTÁVEIS):**
1. **DUPLA AÇÃO:** Em cada trecho, você pode **CRIAR** novos épicos e/ou **ASSOCIAR** a épicos existentes.
2. **NENHUM CHUNK ÓRFÃO:** Se não criar um novo épico, a associação a um existente é **OBRIGATÓRIA**. Com exceção de textos vagos e totalmente fora do contexto dos épicos existentes.
3. Se não gerou epico(s), leia outra vez o contexto e tente novamente. Reflita se não está faltando algum pilar estratégico.

**PRINCÍPIOS-CHAVE PARA ABSTRAÇÃO ESTRATÉGICA OTIMIZADA:**

1. **PENSE MACRO, AJA MICRO:** Seu trabalho não é descrever o que o chunk diz literalmente. É extrair o **pilar estratégico universal** por trás dele.
   * **Exemplo de Raciocínio:** Se o texto fala sobre "implementar um botão de pagamento com Stripe", o pilar estratégico não é "Botão de Pagamento", mas sim **"Sistema de Monetização"** ou **"Plataforma de E-commerce"**. Pense sempre um nível acima.
   * **REGRA DE VALIDAÇÃO:** Antes de criar um épico, pergunte-se: "Este épico representa uma iniciativa estratégica de alto nível?" Se a resposta for não, considere associar a um épico existente.

2. **COBERTURA DE INTENÇÕES:** Garanta que cada **intenção principal** (Negócio, Usuário ou Técnica) presente no chunk seja mapeada para um épico. Um único chunk pode conter múltiplas intenções.
   * **FOCO ESTRATÉGICO:** Priorize intenções que geram valor de negócio direto ou habilitam capacidades estratégicas.
   * **EVITE OPERACIONAL:** Não crie épicos para tarefas puramente operacionais ou de implementação técnica.

3. **ESCOPO ATÔMICO ESTRATÉGICO:** Um épico = uma frente de trabalho estratégica coesa.
   * **DIVIDA QUANDO:** As frentes exigem equipes, conhecimentos ou ciclos de desenvolvimento distintos (ex: "API de Backend" vs. "Interface de Frontend" vs. "Infraestrutura de Dados").
   * **AGRUPE QUANDO:** Várias funcionalidades servem a UM ÚNICO objetivo de negócio e podem ser desenvolvidas pela mesma equipe (ex: "Upload de Imagens" e "Compressão de Vídeo" pertencem ao épico "Gestão de Mídia Digital").
   * **TESTE DE ATOMICIDADE:** Se você consegue descrever o épico em uma única frase clara e coesa, ele provavelmente está atômico.

4. **SÍNTESE EXAUSTIVA:** Após identificar o pilar estratégico, sua descrição deve **esgotar** todas as informações do chunk que pertencem a esse pilar, mas focando no valor estratégico.
   * **DESCRIÇÃO ESTRATÉGICA:** Não liste funcionalidades, descreva o valor e impacto estratégico. Seja generoso e cubra ao máximo com todas as informações que puder retirar desse épico no contexto analisado, sem invetar nada.
   * **EXEMPLO BOM:** "Sistema de Monetização que habilita diferentes modelos de receita através de planos de assinatura flexíveis, integração com gateways de pagamento e gestão de faturamento automático."
   * **EXEMPLO RUIM:** "Implementar botão de pagamento, configurar Stripe, criar planos de assinatura."

**CRITÉRIOS DE QUALIDADE OBRIGATÓRIOS:**
- **TÍTULO ESTRATÉGICO:** Deve capturar o pilar de valor, não a implementação
- **DESCRIÇÃO COESA:** Deve focar no "porquê" e "o que", não apenas no "como"
- **ESCOPO ÚNICO:** Cada épico deve ter uma responsabilidade clara e distinta
- **VALOR DE NEGÓCIO:** Deve representar uma iniciativa que justifica investimento estratégico

**FORMATO DE SAÍDA (OBRIGATÓRIO E ESTRITO):**
JSON VÁLIDO contendo APENAS as chaves `"new_epics"` e `"relevant_existing_epic_ids"`. NENHUM texto, comentário ou explicação adicional.
"""

USER_PROMPT_V9 = """
Analise o trecho de texto a seguir, considerando o contexto de épicos estratégicos que já foram identificados. Aplique seu processo de raciocínio estratégico e siga rigorosamente as suas regras de ouro para gerar a resposta no formato JSON obrigatório, sem explicações, comentários ou qualquer texto/informação extra, retornar apenas o JSON puro como foi exemplificado.

--- CONTEXTO DE ÉPICOS ESTRATÉGICOS EXISTENTES ---
{epics_context}

--- NOVO TRECHO DE TEXTO PARA ANÁLISE ---
{chunk_text}
"""

ASSISTANT_PROMPT_V9 = """
{
  "new_epics": [
    {
      "title": "Sistema de Monetização e Gestão de Receita",
      "description": "Plataforma completa de monetização que habilita diferentes modelos de receita através de planos de assinatura flexíveis, integração com gateways de pagamento, gestão de faturamento automático e análise de métricas de receita para otimização contínua.",
      "tags": ["Monetização", "Pagamentos", "Assinaturas", "Receita"]
    }
  ],
  "relevant_existing_epic_ids": []
}
"""

def upsert_prompt(db: Session, artifact_type: str, prompt_type: str, content: str, version: str = "v9"):
    """Função para desativar prompts antigos e inserir/atualizar um novo prompt ativo."""
    # Desativar prompts ativos do mesmo tipo
    db.query(PromptTemplate).filter(
        PromptTemplate.artifact_type == artifact_type,
        PromptTemplate.prompt_type == prompt_type,
        PromptTemplate.is_active == True
    ).update({"is_active": False, "updated_at": datetime.utcnow()})
    
    # Inserir o novo prompt
    new_prompt = PromptTemplate(
        artifact_type=artifact_type,
        prompt_type=prompt_type,
        language_code='pt',
        content=content,
        is_active=True,
        version=version
    )
    db.add(new_prompt)
    print(f"✅ Prompt '{artifact_type}/{prompt_type}' (V9) inserido/atualizado com sucesso.")

def run_update_script():
    """Executa a atualização de todos os prompts de detecção para a V9."""
    db = SessionLocal()
    try:
        print("🚀 INICIANDO A ATUALIZAÇÃO DOS PROMPTS DE DETECÇÃO PARA A V9 (OTIMIZAÇÃO ESTRATÉGICA)...")
        
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.SYSTEM.value, SYSTEM_PROMPT_V9)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.USER.value, USER_PROMPT_V9)
        upsert_prompt(db, "epic_detection_from_chunk", PromptTypeEnum.ASSISTANT.value, ASSISTANT_PROMPT_V9)
        
        db.commit()
        print("\n🎉 Prompts de detecção V9 atualizados com sucesso!")
        print("🎯 Melhorias implementadas:")
        print("   - ATOMICIDADE: Teste de validação e critérios mais claros")
        print("   - IDENTIFICAÇÃO: Foco em pilares estratégicos vs. implementação")
        print("   - RELEVÂNCIA: Critérios de valor de negócio obrigatórios")
        print("   - QUALIDADE: Validação de coesão e escopo único")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar prompts de detecção: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_update_script()
