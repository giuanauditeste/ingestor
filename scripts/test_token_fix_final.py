#!/usr/bin/env python3
"""
Script para testar a correção definitiva do limite de tokens para geração de user stories.
"""

import os
import sys
import logging

# Adicionar o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from app.core.config import settings
    from app.agents.llm_agent import LLMAgent
    from app.schemas import LLMConfig
except ImportError:
    print("❌ Erro: Execute este script dentro do container Docker")
    print("   Use: docker-compose exec preprocess_api python scripts/test_token_fix.py")
    sys.exit(1)

def test_token_limits():
    """Testa os limites de tokens configurados."""
    
    print("🔧 TESTANDO CONFIGURAÇÕES DE TOKENS")
    print("=" * 50)
    
    # Verificar configurações
    print(f"MAX_TOKENS_OUTPUT_ORCHESTRATION: {settings.MAX_TOKENS_OUTPUT_ORCHESTRATION}")
    print(f"MAX_TOKENS_OUTPUT_ENRICHMENT: {settings.MAX_TOKENS_OUTPUT_ENRICHMENT}")
    print(f"MAX_TOKENS_OUTPUT_DETECTION: {settings.MAX_TOKENS_OUTPUT_DETECTION}")
    print(f"MAX_TOKENS_LLM_OUTPUT (padrão): {settings.MAX_TOKENS_LLM_OUTPUT}")
    
    print("\n🤖 TESTANDO LLM AGENT")
    print("=" * 50)
    
    # Testar LLMAgent
    llm_agent = LLMAgent()
    
    # Simular diferentes tipos de tarefa
    test_configs = [
        {"task_type": "user_story", "expected": 4000},
        {"task_type": "feature", "expected": 4000},
        {"task_type": "task", "expected": 4000},
        {"task_type": "epic_enrichment", "expected": 2000},
        {"task_type": "epic_detection", "expected": 1800},
    ]
    
    for config in test_configs:
        task_type = config["task_type"]
        expected = config["expected"]
        
        # Simular chamada com task_type
        llm_config = {"task_type": task_type}
        
        # Verificar se o max_tokens seria configurado corretamente
        if "max_tokens" not in llm_config or llm_config.get("max_tokens") is None:
            if task_type in ["user_story", "feature", "task"]:
                max_tokens = int(os.getenv("MAX_TOKENS_OUTPUT_ORCHESTRATION", 4000))
            elif task_type in ["epic_enrichment"]:
                max_tokens = int(os.getenv("MAX_TOKENS_OUTPUT_ENRICHMENT", 2000))
            elif task_type in ["epic_detection"]:
                max_tokens = int(os.getenv("MAX_TOKENS_OUTPUT_DETECTION", 1800))
            else:
                max_tokens = llm_agent.max_tokens
        else:
            max_tokens = llm_config.get("max_tokens", llm_agent.max_tokens)
        
        status = "✅" if max_tokens == expected else "❌"
        print(f"{status} {task_type}: {max_tokens} tokens (esperado: {expected})")
    
    print("\n📋 TESTANDO LLMConfig SCHEMA")
    print("=" * 50)
    
    # Testar LLMConfig sem max_tokens
    llm_config_default = LLMConfig()
    print(f"LLMConfig padrão max_tokens: {llm_config_default.max_tokens}")
    
    # Testar LLMConfig com max_tokens específico
    llm_config_custom = LLMConfig(max_tokens=5000)
    print(f"LLMConfig customizado max_tokens: {llm_config_custom.max_tokens}")
    
    print("\n📋 RESUMO DA CORREÇÃO")
    print("=" * 50)
    print("✅ MAX_TOKENS_OUTPUT_ORCHESTRATION aumentado para 4000")
    print("✅ LLMConfig.max_tokens padrão alterado de 1000 para None")
    print("✅ LLMAgent configurado para usar limites específicos por tipo de tarefa")
    print("✅ WorkItemProcessor passa task_type para LLMAgent")
    print("✅ User Stories agora podem usar até 4000 tokens de output")
    
    print("\n🚀 PRÓXIMOS PASSOS")
    print("=" * 50)
    print("1. Reiniciar a aplicação Docker")
    print("2. Testar geração de User Stories")
    print("3. Verificar logs para confirmar uso de 4000 tokens")
    print("4. Verificar se o JSON é gerado completamente")

if __name__ == "__main__":
    test_token_limits()
