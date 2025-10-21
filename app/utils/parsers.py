# preprocess_service/app/utils/parsers.py

import json
from app.schemas import LLMEpicDetectionResponse, NewEpicDetail, EpicEnrichmentLLMResponse, FeatureResponse
from app.utils.logger import setup_logger
from app.models import Feature
from typing import List, Optional
from pydantic import ValidationError
import re

logger = setup_logger(__name__)


def parse_epic_enrichment_response(llm_response_text: str) -> EpicEnrichmentLLMResponse:
    """
    Parses the raw text response from the LLM for Epic enrichment.
    Expected JSON: {"title": "...", "description": "...", "tags": ["..."]}
    """
    logger.debug(f"Attempting to parse LLM enrichment response: {llm_response_text[:200]}...")
    if not llm_response_text or not llm_response_text.strip():
         logger.warning("Received empty or whitespace-only LLM response for enrichment.")
         raise ValueError("Empty LLM response for enrichment.")

    try:
        # Tentar extrair JSON de blocos markdown primeiro
        match = re.search(r"```json\s*({.*?})\s*```", llm_response_text, re.DOTALL | re.IGNORECASE)
        json_str = ""
        if match:
            json_str = match.group(1)
            logger.debug("Found JSON for enrichment within markdown block.")
        else:
            # Fallback: tentar encontrar o primeiro { e último }
            json_start = llm_response_text.find('{')
            json_end = llm_response_text.rfind('}') + 1
            if json_start != -1 and json_end != -1 and json_start < json_end:
                json_str = llm_response_text[json_start:json_end]
                logger.debug("Attempting enrichment parsing between first '{' and last '}'.")
            else: # Se não encontrar, assume que a string inteira é JSON (ou falhará)
                 json_str = llm_response_text


        data = json.loads(json_str)

        # --- INÍCIO DA CORREÇÃO ---
        # Verifica se a descrição é um dicionário e a converte para Markdown.
        if isinstance(data.get("description"), dict):
            logger.warning("LLM returned 'description' as a dictionary. Converting to Markdown string.")
            description_dict = data["description"]
            markdown_str = ""
            for key, value in description_dict.items():
                markdown_str += f"### {key.replace('_', ' ').title()}\n"
                if isinstance(value, dict):
                    for sub_key, sub_value in value.items():
                        markdown_str += f"- **{sub_key.replace('_', ' ').title()}**: {sub_value}\n"
                else:
                    markdown_str += f"{value}\n"
                markdown_str += "\n"
            data["description"] = markdown_str.strip()
        # --- FIM DA CORREÇÃO ---

        parsed_response = EpicEnrichmentLLMResponse(**data) # Validar com o novo schema
        logger.info("LLM enrichment response parsed successfully.")
        return parsed_response

    except json.JSONDecodeError as json_err:
        logger.error(f"JSON Decode Error parsing LLM enrichment response: {json_err}", exc_info=True)
        logger.error(f"Problematic enrichment response text: {llm_response_text}")
        raise ValueError(f"LLM enrichment response was not valid JSON: {json_err}") from json_err
    except Exception as e:
        logger.error(f"Error parsing or validating LLM enrichment response: {e}", exc_info=True)
        logger.error(f"Problematic enrichment response text: {llm_response_text}")
        raise ValueError(f"LLM enrichment response parsing/validation error: {e}") from e

def parse_epic_detection_response(llm_response_text: str) -> LLMEpicDetectionResponse:
    """
    Parses the raw text response from the LLM (expected to contain JSON)
    into the LLMEpicDetectionResponse Pydantic model.
    Handles JSON decoding errors and validates against the schema.
    Attempts to extract JSON even if surrounded by other text.
    """
    logger.debug(f"Attempting to parse LLM response (length {len(llm_response_text)}): {llm_response_text[:500]}...")

    if not llm_response_text or not llm_response_text.strip():
         logger.warning("Received empty or whitespace-only LLM response.")
         return LLMEpicDetectionResponse(new_epics=[], relevant_existing_epic_ids=[])

    try:
        # Attempt 1: Assume the entire response is JSON
        try:
            data = json.loads(llm_response_text)
            parsed_response = LLMEpicDetectionResponse(**data)
            logger.info("LLM response parsed successfully as direct JSON.")
            return parsed_response
        except json.JSONDecodeError:
            logger.debug("Direct JSON parsing failed, attempting extraction.")
        except Exception as pydantic_err:
             logger.error(f"Direct JSON structure is invalid: {pydantic_err}", exc_info=True)
             logger.error(f"Problematic response text: {llm_response_text}")
             raise ValueError(f"LLM response structure validation error: {pydantic_err}") from pydantic_err


        # Attempt 2: Find JSON within ```json ... ``` markdown block
        match = re.search(r"```json\s*({.*?})\s*```", llm_response_text, re.DOTALL | re.IGNORECASE)
        if match:
            json_str = match.group(1)
            logger.debug("Found JSON within markdown block.")
            try:
                data = json.loads(json_str)
                parsed_response = LLMEpicDetectionResponse(**data)
                logger.info("LLM response parsed successfully from markdown block.")
                return parsed_response
            except json.JSONDecodeError as json_err:
                 logger.error(f"JSON Decode Error parsing markdown block content: {json_err}", exc_info=True)
                 logger.error(f"Problematic JSON string: {json_str}")
                 raise ValueError(f"LLM response markdown JSON invalid: {json_err}") from json_err
            except Exception as pydantic_err:
                 logger.error(f"Markdown JSON structure is invalid: {pydantic_err}", exc_info=True)
                 logger.error(f"Problematic JSON string: {json_str}")
                 raise ValueError(f"LLM response markdown JSON validation error: {pydantic_err}") from pydantic_err


        # Attempt 3: Find the first '{' and last '}' - Less robust but common fallback
        json_start = llm_response_text.find('{')
        json_end = llm_response_text.rfind('}') + 1
        if json_start != -1 and json_end != -1 and json_start < json_end:
            json_str = llm_response_text[json_start:json_end]
            logger.debug("Attempting parsing between first '{' and last '}'.")
            try:
                data = json.loads(json_str)
                parsed_response = LLMEpicDetectionResponse(**data)
                logger.info("LLM response parsed successfully using fallback bracket finding.")
                return parsed_response
            except json.JSONDecodeError as json_err:
                logger.error(f"JSON Decode Error parsing fallback brackets content: {json_err}", exc_info=True)
                logger.error(f"Problematic JSON string: {json_str}")
            except Exception as pydantic_err:
                 logger.error(f"Fallback JSON structure is invalid: {pydantic_err}", exc_info=True)
                 logger.error(f"Problematic JSON string: {json_str}")
                 raise ValueError(f"LLM response fallback JSON validation error: {pydantic_err}") from pydantic_err

        logger.error(f"Could not find or parse valid JSON in the LLM response.")
        logger.error(f"Full problematic response: {llm_response_text}")
        raise ValueError("Failed to extract or parse valid JSON from LLM response.")

    except Exception as e:
        logger.error(f"General error parsing or validating LLM response: {e}", exc_info=True)
        logger.error(f"Problematic response text: {llm_response_text}")
        if isinstance(e, ValueError):
            raise e
        else:
            raise ValueError(f"LLM response parsing/validation failed: {e}") from e

def parse_feature_response(response: str, parent_id: Optional[int], prompt_tokens: int, completion_tokens: int) -> List[Feature]:
    """
    Parseia a resposta JSON da LLM para criar uma lista de objetos Feature.
    Espera que 'acceptance_criteria' no JSON seja uma lista de strings.
    Salva 'acceptance_criteria' como uma única string formatada no modelo.

    Args:
        response: A string JSON retornada pela LLM.
        parent_id: O ID do pai hierárquico (ex: Epic ID). Pode ser None.
        prompt_tokens: Número de tokens no prompt.
        completion_tokens: Número de tokens na resposta.

    Returns:
        Uma lista de instâncias do modelo SQLAlchemy Feature.

    Raises:
        ValueError: Se ocorrer um erro durante o parsing ou validação.
    """
    logger.debug(f"Parsing Feature response para parent_id: {parent_id}")
    try:
        features_data = json.loads(response)
        validated_features: List[FeatureResponse] = [] # Schema espera List[str] para AC

        # Lida com resposta sendo um objeto único ou uma lista
        if isinstance(features_data, list):
            if not features_data: # Lista vazia
                 logger.warning("Recebida lista vazia de features da LLM.")
                 return []
            validated_features = [FeatureResponse(**feat) for feat in features_data]
        elif isinstance(features_data, dict):
            validated_features = [FeatureResponse(**features_data)]
        else:
            raise ValueError(f"Formato de resposta inválido para Feature. Esperava lista ou objeto, recebeu {type(features_data)}.")

        features_list: List[Feature] = []
        num_features = len(validated_features)
        
        # Dividir tokens entre as features geradas
        prompt_tokens_per_feature = prompt_tokens // num_features if num_features > 0 else 0
        completion_tokens_per_feature = completion_tokens // num_features if num_features > 0 else 0
        
        for feat_data in validated_features:
            # Formatar a lista de critérios (se existir) em uma string com marcadores
            ac_string: Optional[str] = None
            if feat_data.acceptance_criteria and isinstance(feat_data.acceptance_criteria, list):
                ac_string = "\n".join(f"- {item}" for item in feat_data.acceptance_criteria)
            elif feat_data.acceptance_criteria: # Se não for lista mas existir, tenta converter para string
                 logger.warning(f"acceptance_criteria para Feature '{feat_data.title}' não era uma lista, convertendo para string.")
                 ac_string = str(feat_data.acceptance_criteria)

            # Criar instância do modelo Feature
            new_feature = Feature(
                parent=parent_id, # Define o ID do pai (pode ser None se a FK permitir)
                title=feat_data.title,
                description=feat_data.description,
                acceptance_criteria=ac_string, # Salva a string formatada (ou None)
                prompt_tokens=prompt_tokens_per_feature,
                completion_tokens=completion_tokens_per_feature,
                summary=feat_data.summary
                # Campos como version, is_active, project_id, parent_type são definidos depois
            )
            features_list.append(new_feature)

        logger.info(f"Parsing de {len(features_list)} Feature(s) concluído com sucesso.")
        return features_list

    except ValidationError as e:
        error_message = f"Erro de validação Pydantic ao parsear Feature: {e}"
        logger.error(error_message, exc_info=True)
        # Logar a resposta problemática pode ajudar na depuração
        logger.debug(f"Resposta JSON problemática (Feature): {response}")
        raise ValueError(error_message) from e
    except json.JSONDecodeError as e:
        error_message = f"Erro ao decodificar JSON da resposta de Feature: {e}"
        logger.error(error_message, exc_info=True)
        logger.debug(f"Resposta JSON problemática (Feature): {response}")
        raise ValueError(error_message) from e
    except Exception as e: # Captura outros erros inesperados
        error_message = f"Erro inesperado ao parsear resposta de Feature: {str(e)}"
        logger.error(error_message, exc_info=True)
        raise ValueError(error_message) from e
