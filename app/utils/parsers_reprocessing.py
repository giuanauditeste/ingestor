import json
import re
import logging
from typing import Dict, Any
from pydantic import ValidationError
from app.schemas import (
    EpicResponse, FeatureResponse, UserStoryResponse, TaskResponse,
    BugResponse, IssueResponse, PBIResponse, TestCaseResponse, WBSResponse, AutomationScriptResponse
)

logger = logging.getLogger(__name__)

def parse_epic_update(response: str) -> dict:
    try:
        data = json.loads(response)
        validated = EpicResponse(**data)
        return {
            "title": validated.title,
            "description": validated.description,
            "tags": validated.tags,
            "summary": validated.summary if hasattr(validated, "summary") else None,
            "reflection": validated.reflection
        }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear Epic para reprocessamento: {e}")

def parse_feature_update(response: str) -> Dict[str, Any]:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            if not data:
                raise ValueError("Resposta JSON para atualização de Feature está vazia.")
            data = data[0]
        elif not isinstance(data, dict):
             raise ValueError(f"Formato de resposta inválido para atualização de Feature. Esperava lista ou objeto, recebeu {type(data)}.")
        
        validated = FeatureResponse(**data)
        
        update_dict = {
            "title": validated.title,
            "description": validated.description,
            "acceptance_criteria": validated.acceptance_criteria,
            "summary": validated.summary
        }
        return update_dict
    except (ValidationError, json.JSONDecodeError, Exception) as e:
        raise ValueError(f"Erro ao parsear Feature para reprocessamento: {str(e)}")

def parse_user_story_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = UserStoryResponse(**data)
        return {
            "title": validated.title,
            "description": validated.description,
            "acceptance_criteria": validated.acceptance_criteria,
            "priority": validated.priority
        }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear User Story para reprocessamento: {e}")

def parse_task_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = TaskResponse(**data)
        return {
            "title": validated.title,
            "description": validated.description,
            "estimate": validated.estimate,
            "professional_direction": validated.professional_direction
        }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear Task para reprocessamento: {e}")

def parse_bug_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = BugResponse(**data)
        return { "title": validated.title, "description": validated.description }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear Bug para reprocessamento: {e}")

def parse_issue_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = IssueResponse(**data)
        return { "title": validated.title, "description": validated.description }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear Issue para reprocessamento: {e}")

def parse_pbi_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = PBIResponse(**data)
        return { "title": validated.title, "description": validated.description }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear PBI para reprocessamento: {e}")

def parse_test_case_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = TestCaseResponse(**data)
        return {
            "title": validated.title,
            "gherkin": json.dumps(validated.gherkin),
            "priority": validated.priority,
            "actions": [
                {"step": action.step, "expected_result": action.expected_result}
                for action in validated.actions
            ]
        }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear TestCase para reprocessamento: {e}")

def parse_wbs_update(response: str) -> dict:
    try:
        data = json.loads(response)
        if isinstance(data, list):
            data = data[0]
        validated = WBSResponse(**data)
        return { "wbs": validated.wbs }
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear WBS para reprocessamento: {e}")

def parse_automation_script_update(response: str) -> dict:
    try:
        if not re.match(r'^/\*.*\*/$', response, re.DOTALL):
            raise ValueError("Script deve estar dentro de um comentário de bloco /* */")
        clean_script = re.sub(r'^/\*|\*/$', '', response, flags=re.DOTALL).strip()
        AutomationScriptResponse(script=clean_script)
        return {"script": clean_script}
    except (ValueError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear Automation Script para reprocessamento: {e}")
