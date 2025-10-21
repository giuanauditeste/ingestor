# preprocess_service/app/utils/prompts.py

from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models import PromptTemplate
from app.utils.logger import setup_logger
from typing import Optional, Dict
from sqlalchemy import func

logger = setup_logger(__name__)

def get_prompt_template_content(
    db: Session,
    artifact_type: str,
    prompt_type: str,
    language_code: str
) -> Optional[str]:
    """
    Fetches the content of the most recent active prompt template from the database.
    """
    logger.debug(
        f"Fetching latest active prompt: artifact_type='{artifact_type}', prompt_type='{prompt_type}', lang='{language_code}'"
    )
    try:
        # Primeiro, vamos verificar se existem prompts com esses critérios
        all_prompts = db.query(PromptTemplate).filter(
            PromptTemplate.artifact_type == artifact_type,
            PromptTemplate.prompt_type == prompt_type,
            PromptTemplate.language_code == language_code
        ).all()
        
        logger.debug(f"Found {len(all_prompts)} total prompts for {artifact_type}/{prompt_type}/{language_code}")
        for p in all_prompts:
            logger.debug(f"  - {p.artifact_type} - {p.prompt_type} - {p.language_code} - Active: {p.is_active}")
        
        result_tuple = ( 
            db.query(PromptTemplate.content)
            .filter(
                PromptTemplate.artifact_type == artifact_type,
                PromptTemplate.prompt_type == prompt_type,
                PromptTemplate.language_code == language_code,
                PromptTemplate.is_active == True,
            )
            .order_by(desc(PromptTemplate.version))
            .first()
        )

        if result_tuple:
            logger.info(f"DB QUERY RESULT for '{artifact_type}/{prompt_type}/{language_code}': FOUND")
            return result_tuple[0]
        else:
            logger.warning(
                f"No active prompt template found for artifact_type='{artifact_type}', "
                f"prompt_type='{prompt_type}', language_code='{language_code}'."
            )
            return None
    except Exception as e:
        logger.error(f"Error fetching prompt template from DB: {e}", exc_info=True)
        return None


def get_prompt_data_for_task(
    db: Session,
    template_artifact_type: str,
    language: str,
    format_args: dict
) -> Optional[Dict[str, str]]:
    logger.debug(f"Constructing prompt data for task: {template_artifact_type}, lang: {language}")

    # Mapear idiomas para códigos do banco
    language_mapping = {
        "português": "pt",
        "inglês": "en", 
        "espanhol": "es",
        "pt": "pt",
        "en": "en",
        "es": "es"
    }
    
    language_code = language_mapping.get(language, "pt")
    logger.debug(f"Converted language '{language}' to code '{language_code}'")

    system_content = get_prompt_template_content(db, template_artifact_type, "system", language_code)
    user_template = get_prompt_template_content(db, template_artifact_type, "user", language_code)
    assistant_content = get_prompt_template_content(db, template_artifact_type, "assistant", language_code)

    if not system_content or not user_template:
        logger.error(f"Missing system or user prompt templates for '{template_artifact_type}' in '{language}' (code: '{language_code}').")
        return None
    
    if assistant_content is None:
        assistant_content = "" 
        logger.debug(f"No assistant prompt found for '{template_artifact_type}' in '{language}' (code: '{language_code}'). Using empty string.")

    try:
        user_content = user_template.format(**format_args)
    except KeyError as ke:
        logger.error(f"Placeholder missing in user prompt template '{template_artifact_type}': {ke}", exc_info=True)
        logger.error(f"Template user content was: {user_template}. Args provided for .format(): {list(format_args.keys())}")
        return None
    except Exception as fmt_err:
        logger.error(f"Error formatting user prompt template for '{template_artifact_type}': {fmt_err}", exc_info=True)
        return None

    prompt_data = {
        "system": system_content,
        "user": user_content,
        "assistant": assistant_content
    }
    
    logger.info(f"Prompts carregados para {template_artifact_type} em {language} (código: {language_code})")
    return prompt_data
