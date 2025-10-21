import os
import sys
import requests
import json
import time
from datetime import datetime, timedelta
from jose import jwt

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings
from app.utils.auth import create_access_token

# Configurações da API
API_URL = "http://localhost:8001/api/v1"

# Dados de autenticação (mock para teste)
TEST_USER_ID = "test_user_cloud"
TEST_USER_EMAIL = "test_cloud@example.com"
TEST_USER_PERMISSIONS = ["read", "write", "admin"]

def generate_test_token():
    """Gera um token JWT para o usuário de teste."""
    token_data = {
        "sub": TEST_USER_ID,
        "email": TEST_USER_EMAIL,
        "permissions": TEST_USER_PERMISSIONS
    }
    # Use a SECRET_KEY do settings
    settings.SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    settings.ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
    
    token = create_access_token(token_data, expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    return token

def test_task_generation():
    print("🧪 TESTANDO GERAÇÃO DE TASKS")
    print("============================================================")

    # Gerar token de autenticação
    token = generate_test_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # Dados de teste para gerar tasks a partir de uma user story
    test_data = {
        "parent": 1,  # ID da primeira user story criada
        "parent_type": "user_story",
        "artifact_type": "task",
        "task_type": "task",
        "language": "português",
        "llm_config": {
            "llm": "openai",
            "model": "gpt-3.5-turbo-0125",
            "temperature": 0.7,
            "max_tokens": 4000
        }
    }

    # Enviar requisição de geração de tasks
    print("1️⃣ Enviando requisição de geração de tasks...")
    request_id = None
    try:
        response = requests.post(f"{API_URL}/generate/", headers=headers, data=json.dumps(test_data))
        response.raise_for_status()
        response_data = response.json()
        request_id = response_data["request_id"]
        print(f"   ✅ Requisição enviada - Request ID: {request_id}")
    except requests.exceptions.RequestException as e:
        print(f"   ❌ Falha na requisição: {response.status_code} - {response.text if response else 'No response'}")
        print("❌ TESTE DE GERAÇÃO DE TASKS FALHOU")
        return

    # Monitorar status
    print("\n2️⃣ Monitorando status...")
    max_attempts = 40 # Aumentando o timeout
    for i in range(1, max_attempts + 1):
        try:
            # O endpoint correto para verificar o status de uma request de GERAÇÃO é /requests/{request_id}
            status_response = requests.get(f"{API_URL}/requests/{request_id}", headers=headers)
            status_response.raise_for_status()
            status_data = status_response.json()
            current_status = status_data["status"]
            error_message = status_data.get("error_message")

            print(f"   📊 Status: {current_status} (tentativa {i}/{max_attempts})")

            if current_status == "completed":
                print("   ✅ Processamento concluído com sucesso!")
                break
            elif current_status == "failed":
                print("   ❌ Processamento falhou!")
                print(f"   📋 Erro: {error_message}")
                print("❌ TESTE DE GERAÇÃO DE TASKS FALHOU")
                return
            
            time.sleep(5)
        except requests.exceptions.RequestException as e:
            print(f"   ❌ Erro ao obter status: {e}")
            # Tentar o endpoint de trigger/status como fallback
            try:
                status_response = requests.get(f"{API_URL}/trigger/status/{request_id}", headers=headers)
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    current_status = status_data["status"]
                    error_message = status_data.get("error_message")
                    print(f"   (fallback) 📊 Status: {current_status} (tentativa {i}/{max_attempts})")
                    if current_status == "completed":
                        print("   ✅ Processamento concluído com sucesso!")
                        break
                    elif current_status == "failed":
                        print("   ❌ Processamento falhou!")
                        print(f"   📋 Erro: {error_message}")
                        print("❌ TESTE DE GERAÇÃO DE TASKS FALHOU")
                        return
                else:
                    print(f"   ❌ Fallback também falhou com status {status_response.status_code}")

            except requests.exceptions.RequestException as e2:
                 print(f"   ❌ Erro ao obter status no fallback: {e2}")

            time.sleep(5)
    else:
        print("   ⚠️ Tempo limite excedido. O processamento não foi concluído.")
        print("❌ TESTE DE GERAÇÃO DE TASKS FALHOU")
        return

    print("\n🎉 TESTE DE GERAÇÃO DE TASKS CONCLUÍDO COM SUCESSO!")

if __name__ == "__main__":
    test_task_generation()
