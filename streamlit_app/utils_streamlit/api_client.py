import os
import httpx
import streamlit as st
from typing import Optional, Dict, Any

# Carrega a URL da API a partir das variáveis de ambiente
# Tenta primeiro a variável específica, depois a padrão do Docker, depois localhost para desenvolvimento
PREPROCESS_API_URL = os.getenv("STREAMLIT_PREPROCESS_API_URL") or os.getenv("PREPROCESS_API_URL") or "http://preprocess_api:8001"

def generate_child_artifacts(
    parent_id: int,
    parent_type: str,
    child_type: str,
    language: str,
    llm_config: Optional[Dict[str, Any]] = None,
    work_item_id: Optional[str] = None,
    parent_board_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Dispara a geração de artefatos filhos através da API.

    Args:
        parent_id: O ID do artefato pai.
        parent_type: O tipo do artefato pai (ex: "epic", "feature").
        child_type: O tipo do artefato filho a ser gerado (ex: "feature", "user_story").
        language: O idioma para a geração.
        llm_config: Configurações opcionais do LLM.
        work_item_id: ID opcional do item de trabalho na plataforma de destino.
        parent_board_id: ID opcional do quadro pai na plataforma de destino.

    Returns:
        A resposta da API em formato de dicionário.
    """
    api_endpoint = f"{PREPROCESS_API_URL}/api/v1/generate/"

    payload = {
        "parent": parent_id,
        "parent_type": parent_type,
        "task_type": child_type,
        "language": language,
        "llm_config": llm_config or {},
        "work_item_id": work_item_id,
        "parent_board_id": parent_board_id
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(api_endpoint, json=payload)
            response.raise_for_status()  # Lança uma exceção para códigos de status 4xx/5xx
            return response.json()
    except httpx.HTTPStatusError as e:
        st.error(f"Erro na API ao gerar artefatos: {e.response.status_code} - {e.response.text}")
        return {"error": str(e), "details": e.response.text}
    except httpx.RequestError as e:
        st.error(f"Erro de conexão ao tentar gerar artefatos: {e}")
        st.error(f"URL tentada: {api_endpoint}")
        return {"error": str(e), "details": "Não foi possível conectar à API."}
    except Exception as e:
        st.error(f"Um erro inesperado ocorreu: {e}")
        return {"error": str(e)}
