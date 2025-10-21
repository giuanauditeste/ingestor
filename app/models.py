# preprocess_service/app/models.py
import enum
import uuid
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON, Boolean, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, Mapped, mapped_column, declarative_base
from sqlalchemy.sql import func
import datetime
from typing import Optional, Dict, List

Base = declarative_base()

class PreprocessingStatus(str, enum.Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class ChunkStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING_EPICS = "processing_epics"
    COMPLETED = "completed"
    FAILED = "failed"

class EpicEnrichmentStatus(str, enum.Enum):
    INITIAL_DETECTION = "initial_detection"
    ENRICHMENT_PENDING = "enrichment_pending"
    ENRICHED = "enriched"
    ENRICHMENT_FAILED = "enrichment_failed"

# REMOVIDO ArtifactTypeEnum para usar TaskType que é mais completo
# class ArtifactTypeEnum(str, enum.Enum):
#     EPIC = "epic"

# ADICIONADO TaskType e Status da api_python_v2.2
class TaskType(str, enum.Enum):
    EPIC = "epic"
    FEATURE = "feature"
    USER_STORY = "user_story"
    TASK = "task"
    BUG = "bug"
    ISSUE = "issue"
    PBI = "pbi"
    TEST_CASE = "test_case"
    WBS = "wbs"
    AUTOMATION_SCRIPT = "automation_script"
    PROJECT = "project"

class Status(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing" # Adicionado para unificação
    COMPLETED = "completed"
    FAILED = "failed"

# --- PromptTemplate (Mantém SQLEnum se você criou o tipo no DB) ---
class PromptTypeEnum(str, enum.Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"

class PromptTemplate(Base):
    __tablename__ = "prompt_templates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    prompt_type: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    language_code: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# --- Tabelas Principais (UNIFICADAS) ---
# A tabela PreprocessingRequest foi mesclada na tabela Request.

class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String, ForeignKey('requests.request_id'), index=True)
    team_project_id: Mapped[int] = mapped_column(Integer, index=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    chunk_text_original: Mapped[str] = mapped_column(Text)
    chunk_text_anonymized: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default=ChunkStatus.PENDING.value)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    request = relationship("Request", backref="document_chunks")

class Epic(Base):
    __tablename__ = "epics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    # Campos que podem ser nulos se o épico for criado via /generation
    session_id: Mapped[str | None] = mapped_column(String, ForeignKey('requests.request_id'), index=True, nullable=True)
    team_project_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    enrichment_status: Mapped[str | None] = mapped_column(String(50), default=EpicEnrichmentStatus.INITIAL_DETECTION.value, nullable=True)
    
    # Campos da hierarquia e de contexto
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    parent: Mapped[int | None] = mapped_column(Integer, nullable=True) # Para compatibilidade futura
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    
    # Campos de conteúdo
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    
    # Metadados e versionamento
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Campos de LLM e integração
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

    request = relationship("Request", backref="epics")

class ArtifactChunk(Base):
    __tablename__ = "artifact_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    artifact_id: Mapped[int] = mapped_column(Integer, ForeignKey('epics.id'), index=True)
    artifact_type: Mapped[str] = mapped_column(String(50), default=TaskType.EPIC.value)
    chunk_id: Mapped[int] = mapped_column(Integer, ForeignKey('document_chunks.id'), index=True)
    epic = relationship("Epic", backref="artifact_associations")
    chunk = relationship("DocumentChunk", backref="artifact_associations")

class EpicConsolidationTemp(Base):
    __tablename__ = "epic_consolidation_temp"
    __table_args__ = (UniqueConstraint('session_id', 'temp_epic_title', name='unique_temp_epic_per_session'),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String, ForeignKey('requests.request_id'), nullable=False, index=True)
    temp_epic_title: Mapped[str] = mapped_column(String, nullable=False)
    temp_epic_description: Mapped[str] = mapped_column(Text, nullable=False)
    temp_epic_tags: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    associated_chunk_ids: Mapped[List[int]] = mapped_column(JSONB, nullable=False, default=[])
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    final_epic_id: Mapped[int | None] = mapped_column(Integer, ForeignKey('epics.id'), nullable=True)

class ProcessingEvent(Base):
    __tablename__ = "processing_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[str] = mapped_column(String, ForeignKey('requests.request_id'), nullable=False)
    related_artifact_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    related_artifact_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    event_data: Mapped[Dict | List | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

# --- NOVOS MODELOS DA API_PYTHON_V2.2 (Convertidos para nova sintaxe) ---

class Feature(Base):
    __tablename__ = "features"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, ForeignKey('epics.id'))
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    acceptance_criteria: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class UserStory(Base):
    __tablename__ = "user_stories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, ForeignKey('features.id'))
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    acceptance_criteria: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str | None] = mapped_column(String)
    dod: Mapped[str | None] = mapped_column(Text, nullable=True)
    dor: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, ForeignKey('user_stories.id'))
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    estimate: Mapped[str | None] = mapped_column(String)
    professional_direction: Mapped[str | None] = mapped_column(String(100), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class Bug(Base):
    __tablename__ = "bugs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_id: Mapped[int | None] = mapped_column(Integer, ForeignKey('issues.id'), nullable=True)
    user_story_id: Mapped[int | None] = mapped_column(Integer, ForeignKey('user_stories.id'), nullable=True)
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    repro_steps: Mapped[str | None] = mapped_column(Text)
    system_info: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[dict | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class Issue(Base):
    __tablename__ = "issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_story_id: Mapped[int] = mapped_column(Integer, ForeignKey('user_stories.id'))
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[dict | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class PBI(Base):
    __tablename__ = "pbis"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    feature_id: Mapped[int] = mapped_column(Integer, ForeignKey('features.id'))
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[dict | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class Request(Base):
    __tablename__ = "requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[str] = mapped_column(String, unique=True, index=True)
    
    # --- Campos de Geração ---
    parent: Mapped[int] = mapped_column(Integer) # NOT NULL no banco
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    artifact_type: Mapped[str | None] = mapped_column(String, nullable=True)
    artifact_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    
    # --- Campos Essenciais ---
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    task_type: Mapped[str] = mapped_column(String) # Tipo da tarefa/job
    status: Mapped[str] = mapped_column(String, default=Status.PENDING.value)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # --- Metadados de Integração ---
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)
    
    # --- Colunas adicionadas da unificação com PreprocessingRequest ---
    team_project_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_by: Mapped[str | None] = mapped_column(String, nullable=True)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    use_anonymization: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    total_completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    
    # --- Timestamps ---
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class TestCase(Base):
    __tablename__ = "test_cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, ForeignKey('user_stories.id'))
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    gherkin: Mapped[dict | None] = mapped_column(JSON)
    script: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    priority: Mapped[str | None] = mapped_column(String)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)
    actions = relationship("Action", back_populates="test_case", cascade="all, delete-orphan")

class Action(Base):
    __tablename__ = "actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    test_case_id: Mapped[int] = mapped_column(Integer, ForeignKey('test_cases.id'))
    step: Mapped[str | None] = mapped_column(Text)
    expected_result: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    test_case = relationship("TestCase", back_populates="actions")
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

class WBS(Base):
    __tablename__ = "wbs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent: Mapped[int] = mapped_column(Integer, ForeignKey('epics.id'))
    parent_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    wbs: Mapped[dict | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reflection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    work_item_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_board_id: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(50), nullable=True)