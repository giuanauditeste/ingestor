#!/usr/bin/env python3
"""
Script para testar a geração de épicos com autenticação.
"""

import requests
import json
import time
from jose import jwt
from datetime import datetime, timedelta

def create_test_token():
    """Cria um token JWT de teste."""
    secret_key = "your-secret-key-change-in-production"
    algorithm = "HS256"
    
    payload = {
        "sub": "test_user_123",
        "email": "test@example.com",
        "permissions": ["read", "write", "admin"],
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token

def test_epic_generation_with_auth():
    """Testa a geração de épicos via API com autenticação."""
    
    print("🧪 TESTANDO GERAÇÃO DE ÉPICOS COM AUTENTICAÇÃO")
    print("=" * 60)
    
    # URL da API
    api_url = "http://localhost:8001"
    
    # Criar token de teste
    token = create_test_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # Dados de teste
    test_data = {
        "team_project_id": 123,
        "language": "português",
        "perform_anonymization": True,
        "text": """
        Sistema de Gestão de Vendas Online
        
        O sistema deve permitir que clientes naveguem por produtos, adicionem itens ao carrinho, 
        realizem checkout e acompanhem seus pedidos. Os administradores devem poder gerenciar 
        produtos, visualizar relatórios de vendas e controlar o estoque.
        
        Funcionalidades principais:
        - Catálogo de produtos com busca e filtros
        - Carrinho de compras
        - Processo de checkout
        - Gestão de usuários
        - Relatórios de vendas
        - Controle de estoque
        """
    }
    
    try:
        # 1. Testar health check
        print("1️⃣ Testando health check...")
        response = requests.get(f"{api_url}/api/v1/health")
        if response.status_code == 200:
            print("   ✅ Health check OK")
        else:
            print(f"   ❌ Health check falhou: {response.status_code}")
            return False
        
        # 2. Enviar requisição de preprocessamento
        print("\n2️⃣ Enviando requisição de preprocessamento...")
        response = requests.post(f"{api_url}/api/v1/preprocess", json=test_data, headers=headers)
        
        if response.status_code == 200:
            result = response.json()
            request_id = result.get("request_id")
            print(f"   ✅ Requisição enviada - Request ID: {request_id}")
        else:
            print(f"   ❌ Falha na requisição: {response.status_code} - {response.text}")
            return False
        
        # 3. Monitorar status
        print("\n3️⃣ Monitorando status...")
        max_attempts = 30  # 5 minutos
        attempt = 0
        
        while attempt < max_attempts:
            response = requests.get(f"{api_url}/api/v1/status/{request_id}", headers=headers)
            
            if response.status_code == 200:
                status_data = response.json()
                status = status_data.get("status", "unknown")
                print(f"   📊 Status: {status} (tentativa {attempt + 1}/{max_attempts})")
                
                if status == "completed":
                    print("   ✅ Processamento concluído!")
                    break
                elif status == "failed":
                    print("   ❌ Processamento falhou!")
                    print(f"   📋 Erro: {status_data.get('error_message', 'Erro desconhecido')}")
                    return False
                
                time.sleep(10)  # Aguardar 10 segundos
                attempt += 1
            else:
                print(f"   ⚠️ Erro ao verificar status: {response.status_code}")
                time.sleep(5)
                attempt += 1
        
        if attempt >= max_attempts:
            print("   ⏰ Timeout - Processamento não concluído em 5 minutos")
            return False
        
        print("   ✅ Teste de geração de épicos concluído com sucesso!")
        return True
        
    except Exception as e:
        print(f"❌ Erro durante o teste: {e}")
        return False

if __name__ == "__main__":
    success = test_epic_generation_with_auth()
    if success:
        print("\n🎉 TESTE DE GERAÇÃO DE ÉPICOS PASSOU!")
        print("✅ Banco na nuvem funcionando corretamente")
    else:
        print("\n❌ TESTE DE GERAÇÃO DE ÉPICOS FALHOU")
        print("Verifique os logs para mais detalhes")
    
    exit(0 if success else 1)
