import json
from typing import List, Any, Dict, Optional
from app.models import Epic, Feature, UserStory, Task, Bug, Issue, PBI, TestCase, Action, WBS
from app.schemas import EpicResponse, FeatureResponse, UserStoryResponse, TaskResponse, BugResponse, IssueResponse, PBIResponse, TestCaseResponse, ActionResponse, WBSResponse, AutomationScriptResponse
from pydantic import ValidationError
import logging
import re

logger = logging.getLogger(__name__)

def parse_epic_response(response: str, prompt_tokens: int, completion_tokens: int) -> Epic:
    try:
        data = json.loads(response)
        validated_response = EpicResponse(**data)
        epic = Epic(
            title=validated_response.title,
            description=validated_response.description,
            tags=validated_response.tags,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            reflection=validated_response.reflection
        )
        if hasattr(validated_response, 'summary') and validated_response.summary is not None:
            epic.summary = validated_response.summary
        return epic
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de Épico: {str(e)}")

def parse_wbs_response(response: str, parent_id: int, prompt_tokens: int, completion_tokens: int) -> WBS:
    try:
        data = json.loads(response)
        validated_response = WBSResponse(**data)
        return WBS(
            parent=parent_id,
            wbs=validated_response.wbs,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens
        )
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de WBS: {str(e)}")

def parse_feature_response(response: str, parent_id: Optional[int], prompt_tokens: int, completion_tokens: int) -> List[Feature]:
    try:
        # Log da resposta para debug em caso de erro
        logger.debug(f"Parsing feature response (length: {len(response)}): {response[:500]}...")
        
        # Limpar e validar a resposta antes do parsing
        cleaned_response = response.strip()
        if not cleaned_response:
            raise ValueError("Resposta vazia recebida")
        
        # Verificar se a resposta começa e termina com colchetes
        if not cleaned_response.startswith('[') or not cleaned_response.endswith(']'):
            logger.warning(f"Resposta não está no formato esperado. Início: {cleaned_response[:50]}, Fim: {cleaned_response[-50:]}")
            # Tentar extrair JSON válido
            start_idx = cleaned_response.find('[')
            end_idx = cleaned_response.rfind(']')
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                cleaned_response = cleaned_response[start_idx:end_idx+1]
                logger.info(f"Extraído JSON válido: {cleaned_response[:100]}...")
            else:
                # Tentar corrigir JSON truncado adicionando fechamento
                if cleaned_response.startswith('[') and not cleaned_response.endswith(']'):
                    logger.warning("Tentando corrigir JSON truncado...")
                    # Encontrar o último objeto completo
                    last_complete_obj = cleaned_response.rfind('}')
                    if last_complete_obj != -1:
                        cleaned_response = cleaned_response[:last_complete_obj+1] + ']'
                        logger.info(f"JSON corrigido: {cleaned_response[:100]}...")
                    else:
                        raise ValueError("Não foi possível corrigir JSON truncado")
                else:
                    raise ValueError("Não foi possível extrair JSON válido da resposta")
        
        features_data = json.loads(cleaned_response)
        validated_features: List[FeatureResponse] = []
        if isinstance(features_data, list):
            if not features_data:
                 return []
            validated_features = [FeatureResponse(**feat) for feat in features_data]
        elif isinstance(features_data, dict):
            validated_features = [FeatureResponse(**features_data)]
        else:
            raise ValueError(f"Formato de resposta inválido para Feature. Esperava lista ou objeto, recebeu {type(features_data)}.")

        features_list: List[Feature] = []
        for feat_data in validated_features:
            new_feature = Feature(
                parent=parent_id,
                title=feat_data.title,
                description=feat_data.description,
                acceptance_criteria=None,  # Removido - não mais usado
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                summary=feat_data.summary
            )
            features_list.append(new_feature)
        return features_list
    except (ValidationError, json.JSONDecodeError, Exception) as e:
        raise ValueError(f"Erro ao parsear resposta de Feature: {str(e)}")

def parse_user_story_response(response: str, parent_id: int, prompt_tokens: int, completion_tokens: int) -> List[UserStory]:
    try:
        cleaned_response = response.strip()
        # Adiciona tratamento para extrair JSON de blocos de código, se necessário
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        elif cleaned_response.startswith("```"):
            cleaned_response = cleaned_response[3:-3].strip()

        user_stories_data = json.loads(cleaned_response)
        
        if not isinstance(user_stories_data, list):
            user_stories_data = [user_stories_data]

        validated_user_stories = [UserStoryResponse(**story) for story in user_stories_data]
        
        return [
            UserStory(
                parent=parent_id,
                title=validated_story.title,
                description=validated_story.description,
                acceptance_criteria=json.dumps(validated_story.acceptance_criteria, ensure_ascii=False),  # Converter lista para JSON string
                priority=validated_story.priority,
                dor=json.dumps(validated_story.definition_of_ready, ensure_ascii=False) if validated_story.definition_of_ready else None,  # Converter lista para JSON string
                dod=json.dumps(validated_story.definition_of_done, ensure_ascii=False) if validated_story.definition_of_done else None,   # Converter lista para JSON string
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            ) for validated_story in validated_user_stories
        ]
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de User Story: {str(e)}")

def parse_task_response(response: str, parent_id: int, prompt_tokens: int, completion_tokens: int) -> List[Task]:
    try:
        tasks_data = json.loads(response)
        if isinstance(tasks_data, list):
            validated_tasks = [TaskResponse(**task) for task in tasks_data]
            return [
                Task(
                    parent=parent_id,
                    title=validated_task.title,
                    description=validated_task.description,
                    estimate=validated_task.estimate,
                    professional_direction=validated_task.professional_direction,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                ) for validated_task in validated_tasks
            ]
        elif isinstance(tasks_data, dict):
            validated_task = TaskResponse(**tasks_data)
            return [Task(
                parent=parent_id,
                title=validated_task.title,
                description=validated_task.description,
                estimate=validated_task.estimate,
                professional_direction=validated_task.professional_direction,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )]
        else:
            raise ValueError("Formato de resposta inválido para Task.")
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de Task: {str(e)}")

def parse_test_case_response(response: str, parent_id: int, prompt_tokens: int, completion_tokens: int) -> List[TestCase]:
    try:
        test_cases_data = json.loads(response)
        test_cases = []
        if isinstance(test_cases_data, list):
            for test_case_data in test_cases_data:
                validated_test_case = TestCaseResponse(**test_case_data)
                test_case = TestCase(
                    parent=parent_id,
                    title=validated_test_case.title,
                    gherkin=json.dumps(validated_test_case.gherkin),
                    priority=validated_test_case.priority,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens
                )
                for action_data in validated_test_case.actions:
                    action = Action(step=action_data.step, expected_result=action_data.expected_result)
                    test_case.actions.append(action)
                test_cases.append(test_case)
        elif isinstance(test_cases_data, dict):
            validated_test_case = TestCaseResponse(**test_cases_data)
            test_case = TestCase(
                parent=parent_id,
                title=validated_test_case.title,
                gherkin=json.dumps(validated_test_case.gherkin),
                priority=validated_test_case.priority,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens
            )
            for action_data in validated_test_case.actions:
                action = Action(step=action_data.step, expected_result=action_data.expected_result)
                test_case.actions.append(action)
            test_cases.append(test_case)
        else:
            raise ValueError("Formato inválido para TestCase.")
        return test_cases
    except (json.JSONDecodeError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear TestCase: {str(e)}")

def parse_automation_script_response(generated_text: str, prompt_tokens: int, completion_tokens: int) -> str:
    try:
        if not re.match(r'^/\*.*\*/$', generated_text, re.DOTALL):
            raise ValueError("Script deve estar dentro de um comentário de bloco /* */")
        clean_script = re.sub(r'^/\*|\*/$', '', generated_text, flags=re.DOTALL).strip()
        AutomationScriptResponse(script=clean_script)
        return clean_script
    except (ValueError, ValidationError) as e:
        raise ValueError(f"Erro ao validar script de automação: {str(e)}")

def parse_bug_response(response: str, issue_id: int, user_story_id: int, prompt_tokens: int, completion_tokens: int) -> List[Bug]:
    try:
        bugs = json.loads(response)
        validated_bugs = [BugResponse(**bug_data["bug"]) for bug_data in bugs]
        return [
            Bug(
                user_story_id=user_story_id,
                issue_id=issue_id,
                title=validated_bug.title,
                repro_steps=validated_bug.reproSteps,
                system_info=validated_bug.systemInfo,
                tags=validated_bug.tags,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens
            ) for _, validated_bug in zip(bugs, validated_bugs)
        ]
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de Bug: {str(e)}")

def parse_issue_response(response: str, user_story_id: int, prompt_tokens: int, completion_tokens: int) -> List[Issue]:
    try:
        issues = json.loads(response)
        validated_issues = [IssueResponse(**issue_data["issue"]) for issue_data in issues]
        return [
            Issue(
                user_story_id=user_story_id,
                title=validated_issue.title,
                description=validated_issue.description,
                tags=validated_issue.tags,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens
            ) for _, validated_issue in zip(issues, validated_issues)
        ]
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de Issue: {str(e)}")

def parse_pbi_response(response: str, feature_id: int, prompt_tokens: int, completion_tokens: int) -> List[PBI]:
    try:
        pbis = json.loads(response)
        validated_pbis = [PBIResponse(**pbi_data["pbi"]) for pbi_data in pbis]
        return [
            PBI(
                feature_id=feature_id,
                title=validated_pbi.title,
                description=validated_pbi.description,
                tags=validated_pbi.tags,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens
            ) for _, validated_pbi in zip(pbis, validated_pbis)
        ]
    except (json.JSONDecodeError, KeyError, ValidationError) as e:
        raise ValueError(f"Erro ao parsear resposta de PBI: {str(e)}")
