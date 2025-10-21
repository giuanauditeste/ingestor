from typing import List, Optional, Tuple
from app.workers.processors.base import WorkItemProcessor
from app.models import Status, TaskType, Epic, Feature, UserStory, Task, TestCase, WBS, Bug, Issue, PBI, Action
from datetime import datetime
import logging
from uuid import UUID
from app.utils import parsers_reprocessing as prp

logger = logging.getLogger(__name__)

class WorkItemReprocessor(WorkItemProcessor):
    def _process_item(
        self,
        task_type_enum: TaskType,
        parent: Optional[int],
        prompt_tokens: int,
        completion_tokens: int,
        work_item_id: Optional[str],
        parent_board_id: Optional[str],
        generated_text: str,
        artifact_id: Optional[int] = None,
        project_id: Optional[UUID] = None,
        parent_type: Optional[TaskType] = None,
        platform: Optional[str] = None
    ) -> Tuple[List[int], int]:
        
        if artifact_id is None:
            raise ValueError("artifact_id não pode ser None para reprocessamento.")

        existing_item = self._get_existing_item(task_type_enum, artifact_id)
        if not existing_item:
            raise ValueError(f"Item do tipo {task_type_enum.value} com ID {artifact_id} não encontrado para reprocessamento.")

        parent_id_for_parser = getattr(existing_item, 'parent', None)

        updated_data = self._parse_updated_item(
            task_type=task_type_enum,
            generated_text=generated_text
        )

        existing_item.prompt_tokens = (existing_item.prompt_tokens or 0) + prompt_tokens
        existing_item.completion_tokens = (existing_item.completion_tokens or 0) + completion_tokens
        existing_item.version += 1
        existing_item.updated_at = datetime.now()
        if work_item_id is not None: existing_item.work_item_id = work_item_id
        if parent_board_id is not None: existing_item.parent_board_id = parent_board_id
        if platform and not existing_item.platform:
            existing_item.platform = platform

        for key, value in updated_data.items():
            if key == "acceptance_criteria" and isinstance(value, list):
                setattr(existing_item, key, "\n".join(f"- {item}" for item in value))
            elif key == "actions" and task_type_enum == TaskType.TEST_CASE:
                self._update_actions(existing_item, value)
            else:
                setattr(existing_item, key, value)
        
        self.db.flush()
        return [existing_item.id], existing_item.version

    def _get_existing_item(self, task_type: TaskType, artifact_id: int):
        model_map = {
            TaskType.EPIC: Epic, TaskType.FEATURE: Feature, TaskType.USER_STORY: UserStory,
            TaskType.TASK: Task, TaskType.BUG: Bug, TaskType.ISSUE: Issue, TaskType.PBI: PBI,
            TaskType.TEST_CASE: TestCase, TaskType.WBS: WBS,
        }
        model = model_map.get(task_type)
        if model is None:
            raise ValueError(f"Modelo para {task_type} não encontrado.")
        return self.db.query(model).filter_by(id=artifact_id).first()

    def _parse_updated_item(self, task_type: TaskType, generated_text: str) -> dict:
        parser_map = {
            TaskType.EPIC: prp.parse_epic_update, TaskType.FEATURE: prp.parse_feature_update,
            TaskType.USER_STORY: prp.parse_user_story_update, TaskType.TASK: prp.parse_task_update,
            TaskType.BUG: prp.parse_bug_update, TaskType.ISSUE: prp.parse_issue_update,
            TaskType.PBI: prp.parse_pbi_update, TaskType.TEST_CASE: prp.parse_test_case_update,
            TaskType.WBS: prp.parse_wbs_update, TaskType.AUTOMATION_SCRIPT: prp.parse_automation_script_update,
        }
        parser = parser_map.get(task_type)
        if not parser:
            raise ValueError(f"Parser para {task_type} não encontrado.")
        return parser(generated_text)

    def _update_actions(self, test_case: TestCase, new_actions: List[dict]):
        self.db.query(Action).filter(Action.test_case_id == test_case.id).delete()
        for action_data in new_actions:
            new_action = Action(
                step=action_data.get("step"),
                expected_result=action_data.get("expected_result"),
                platform=test_case.platform
            )
            test_case.actions.append(new_action)
