from typing import List, Optional, Tuple
from app.workers.processors.base import WorkItemProcessor
from app.models import Status, TaskType, Epic, Feature, UserStory, Task, TestCase, WBS, Bug, Issue, PBI, Action
from app.utils import artifact_parsers as parsers
from sqlalchemy.orm import Session
import logging
from datetime import datetime
from uuid import UUID
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

class WorkItemCreator(WorkItemProcessor):
    def _process_item(self, task_type_enum: TaskType, parent: int, prompt_tokens: int, completion_tokens: int,
                      work_item_id: Optional[int], parent_board_id: Optional[int], generated_text: str,
                      artifact_id: Optional[int] = None, project_id: Optional[UUID] = None, 
                      parent_type: Optional[TaskType] = None, platform: Optional[str] = None) -> Tuple[List[int], int]:
        new_version = 1
        if parent is not None:
            # Buscar TODAS as features para calcular versão
            all_existing_items = self.get_existing_items(self.db, task_type_enum, parent, parent_type)
            
            # Calcular nova versão baseada em TODAS as features
            new_version = self.get_new_version(all_existing_items)
            
            # Desativar apenas as features ATIVAS
            active_items = [item for item in all_existing_items if item.is_active]
            self.deactivate_existing_items(self.db, active_items, task_type_enum)
        
        item_ids = self.create_new_items(
            db=self.db,
            task_type=task_type_enum,
            generated_text=generated_text,
            parent=parent,
            parent_type=parent_type,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            version=new_version,
            work_item_id=work_item_id,
            parent_board_id=parent_board_id,
            project_id=project_id,
            platform=platform
        )
        return item_ids, new_version

    def create_new_items(self, db: Session, task_type: TaskType, generated_text: str, parent: Optional[int], 
                         parent_type: Optional[TaskType], prompt_tokens: int, 
                         completion_tokens: int, version: int, work_item_id: Optional[str], 
                         parent_board_id: Optional[str], project_id: Optional[UUID] = None, platform: Optional[str] = None) -> List[int]:
        parser_map = {
            TaskType.EPIC: (parsers.parse_epic_response, Epic),
            TaskType.FEATURE: (parsers.parse_feature_response, Feature),
            TaskType.USER_STORY: (parsers.parse_user_story_response, UserStory),
            TaskType.TASK: (parsers.parse_task_response, Task),
            TaskType.BUG: (parsers.parse_bug_response, Bug),
            TaskType.ISSUE: (parsers.parse_issue_response, Issue),
            TaskType.PBI: (parsers.parse_pbi_response, PBI),
            TaskType.TEST_CASE: (parsers.parse_test_case_response, TestCase),
            TaskType.WBS: (parsers.parse_wbs_response, WBS),
            TaskType.AUTOMATION_SCRIPT: (parsers.parse_automation_script_response, None),
        }

        parser, model = parser_map[task_type]
        item_ids = []

        if task_type == TaskType.AUTOMATION_SCRIPT:
            automation_script = parser(generated_text, prompt_tokens, completion_tokens)
            parent_test_case = db.query(TestCase).filter(TestCase.id == parent).first()
            if parent_test_case:
                parent_test_case.script = automation_script
                parent_test_case.prompt_tokens = (parent_test_case.prompt_tokens or 0) + prompt_tokens
                parent_test_case.completion_tokens = (parent_test_case.completion_tokens or 0) + completion_tokens
                parent_test_case.updated_at = datetime.now()
                db.flush()
                db.refresh(parent_test_case)
                item_ids.append(parent_test_case.id)
                return item_ids
            else:
                raise ValueError(f"TestCase pai com ID {parent} não encontrado para Automation Script.")
        
        # Chamar o parser com os argumentos corretos baseado no tipo
        if task_type == TaskType.EPIC:
            new_items_parsed = parser(generated_text, prompt_tokens, completion_tokens)
        elif task_type == TaskType.AUTOMATION_SCRIPT:
            new_items_parsed = parser(generated_text, prompt_tokens, completion_tokens)
        elif task_type == TaskType.BUG:
            # Bug precisa de issue_id e user_story_id
            # Por enquanto, vamos usar parent como user_story_id e None como issue_id
            new_items_parsed = parser(generated_text, None, parent, prompt_tokens, completion_tokens)
        elif task_type == TaskType.ISSUE:
            # Issue precisa de user_story_id
            new_items_parsed = parser(generated_text, parent, prompt_tokens, completion_tokens)
        elif task_type == TaskType.PBI:
            # PBI precisa de feature_id
            new_items_parsed = parser(generated_text, parent, prompt_tokens, completion_tokens)
        else:
            # Para FEATURE, USER_STORY, TASK, TEST_CASE, WBS
            new_items_parsed = parser(generated_text, parent, prompt_tokens, completion_tokens)
        
        if not isinstance(new_items_parsed, list):
            new_items_parsed = [new_items_parsed] if new_items_parsed is not None else []

        # --- LÓGICA DE DIVISÃO DE TOKENS CORRIGIDA ---
        num_items = len(new_items_parsed)
        prompt_tokens_per_item = prompt_tokens // num_items if num_items > 0 else 0
        completion_tokens_per_item = completion_tokens // num_items if num_items > 0 else 0
        
        logger.info(f"[TOKEN_RATEAMENTO] Distribuindo tokens entre {num_items} {task_type.value}(s): PT={prompt_tokens_per_item}, CT={completion_tokens_per_item}")
        
        for item in new_items_parsed:
            item.version = version
            item.is_active = True
            item.work_item_id = work_item_id
            item.parent_board_id = parent_board_id
            if project_id: item.project_id = project_id
            item.parent = parent
            item.parent_type = parent_type.value if parent_type else None
            item.updated_at = datetime.now()
            
            # Atribui os tokens divididos
            if hasattr(item, 'prompt_tokens'):
                item.prompt_tokens = prompt_tokens_per_item
            if hasattr(item, 'completion_tokens'):
                item.completion_tokens = completion_tokens_per_item

            if hasattr(item, 'platform') and platform:
                item.platform = platform
            if task_type == TaskType.TEST_CASE and hasattr(item, 'actions'):
                for action in item.actions:
                    action.version = version
                    action.is_active = True
                    if hasattr(action, 'platform') and platform:
                        action.platform = platform
        
        if new_items_parsed:
            db.add_all(new_items_parsed)
            db.flush()
            item_ids.extend([item.id for item in new_items_parsed if hasattr(item, 'id')])
            
        return item_ids
