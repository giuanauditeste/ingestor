from pydantic import BaseModel, Field, UUID4, validator, root_validator
from typing import List, Dict, Optional, Any, Union
from .models import EpicEnrichmentStatus
import enum
from datetime import datetime

class EstimateRequest(BaseModel):
    text: str = Field(..., description="The full text to be processed.")
    project_id: int = Field(..., description="The ID of the project (team_project_id).")
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None

class EstimateResponse(BaseModel):
    chars: int = Field(..., description="Total number of characters in the input text.")
    words: int = Field(..., description="Estimated number of words in the input text.")
    estimated_input_tokens: int = Field(..., description="Estimated number of tokens based on the input text and tokenizer.")
    estimated_chunks: int = Field(..., description="Estimated number of chunks to be generated.")
    estimated_llm_cost: float = Field(..., description="Estimated cost for the LLM calls during Epic detection (USD).")
    cost_currency: str = Field("USD", description="Currency of the estimated cost.")

class NewEpicDetail(BaseModel):
    title: str
    description: str
    tags: List[str] = Field(default_factory=list)

class LLMEpicDetectionResponse(BaseModel):
    new_epics: List[NewEpicDetail] = Field(default_factory=list)
    relevant_existing_epic_ids: List[int] = Field(default_factory=list)

class EpicEnrichmentLLMResponse(BaseModel):
    title: str
    description: str
    tags: List[str] = Field(default_factory=list)

class TriggerMessage(BaseModel):
    request_id: str
    project_id: int
    text: str

class NotificationMessage(BaseModel):
    request_id: str
    status: str
    epic_ids: List[int] = Field(default_factory=list)
    error_message: Optional[str] = None

class EpicResponseSchema(BaseModel):
    id: int
    request_id: str
    project_id: int
    title: Optional[str] = None
    description: Optional[str] = None
    version: int
    is_active: bool
    enrichment_status: EpicEnrichmentStatus
    tags: Optional[List[str]] = []
    
    class Config:
        from_attributes = True

# New schemas for trigger endpoints
class PreprocessTriggerRequest(BaseModel):
    team_project_id: int = Field(..., description="The team project ID.")
    project_id: Optional[str] = Field(None, description="The project ID.")
    text: str = Field(..., description="The full text to be processed.")
    language: str = Field(default="português", description="Language for processing.")
    perform_anonymization: bool = Field(default=True, description="Whether to perform text anonymization.")
    
    # Novos campos para padronização
    platform: Optional[str] = Field(None, description="Platform (e.g., 'azure', 'jira').")
    work_item_id: Optional[str] = Field(None, description="Work item ID from the platform, if applicable.")
    parent_board_id: Optional[str] = Field(None, description="Parent board ID from the platform, if applicable.")
    version: Optional[int] = Field(None, description="Version number, if applicable.")

class PreprocessTriggerResponse(BaseModel):
    request_id: str = Field(..., description="Unique request ID for tracking.")
    status: str = Field(..., description="Status of the trigger operation.")
    message: str = Field(..., description="Human-readable message about the operation.")

class OrchestrationTriggerRequest(BaseModel):
    project_id: str = Field(..., description="The project ID.")
    parent_artifact_type: str = Field(..., description="Type of parent artifact (e.g., 'epic', 'feature').")
    parent_artifact_ids: List[int] = Field(..., description="List of parent artifact IDs.")
    child_artifact_type_to_generate: str = Field(..., description="Type of child artifact to generate (e.g., 'feature', 'user_story').")
    language: str = Field(default="português", description="Language for processing.")
    use_anonymization: bool = Field(default=True, description="Whether to use anonymized text.")

class OrchestrationTriggerResponse(BaseModel):
    request_id: str = Field(..., description="Unique request ID for tracking.")
    status: str = Field(..., description="Status of the orchestration operation.")
    message: str = Field(..., description="Human-readable message about the operation.")

class JobStatusResponse(BaseModel):
    """Schema unificado para resposta de status de qualquer job/requisição."""
    request_id: str = Field(..., description="ID único da requisição.")
    task_type: str = Field(..., description="Tipo da tarefa executada.")
    status: str = Field(..., description="Status atual da requisição (pending, processing, completed, failed).")
    
    # Detalhes do artefato, se aplicável
    parent: int = Field(..., description="ID do item pai.")
    parent_type: Optional[str] = Field(None, description="Tipo do item pai.")
    artifact_type: Optional[str] = Field(None, description="Tipo de artefato gerado/processado.")
    artifact_id: Optional[int] = Field(None, description="ID do artefato gerado/processado.")
    
    # Timestamps e erros
    created_at: datetime = Field(..., description="Data de criação da requisição.")
    updated_at: Optional[datetime] = Field(None, description="Data da última atualização.")
    processed_at: Optional[datetime] = Field(None, description="Data de processamento da requisição (se completada).")
    error_message: Optional[str] = Field(None, description="Mensagem de erro se a requisição falhou.")

    # Contexto adicional
    project_id: Optional[str] = Field(None, description="ID do Projeto (UUID) associado à requisição, se disponível.")
    platform: Optional[str] = Field(None, description="Plataforma de destino (azure ou jira).")
    
    class Config:
        from_attributes = True

class GeneratedRequest(BaseModel):
    parent_id: int = Field(..., description="ID of the parent artifact.")
    chunk_id: Optional[int] = Field(None, description="ID of the chunk processed.")
    child_type: str = Field(..., description="Type of child artifact generated.")
    api_request_id: Optional[str] = Field(None, description="Request ID from the main API.")
    status: str = Field(..., description="Status of the generation request.")

class OrchestrationStatusResponse(BaseModel):
    request_id: str = Field(..., description="Unique request ID.")
    status: str = Field(..., description="Status of the orchestration.")
    generated_requests: List[GeneratedRequest] = Field(default_factory=list, description="List of generated requests.")
    error_message: Optional[str] = Field(None, description="Error message if orchestration failed.")
    phase: str = Field(..., description="Current phase of processing.")

# Health check schemas
class HealthResponse(BaseModel):
    status: str = Field(..., description="Overall health status.")
    services: Dict[str, Dict[str, str]] = Field(..., description="Status of individual services.")
    timestamp: str = Field(..., description="Timestamp of the health check.")

class CacheStatsResponse(BaseModel):
    type: str = Field(..., description="Type of cache (redis/memory).")
    total_keys: Optional[int] = Field(None, description="Total number of keys in cache.")
    memory_usage: Optional[str] = Field(None, description="Memory usage information.")
    connected_clients: Optional[int] = Field(None, description="Number of connected clients (Redis only).")
    keyspace_hits: Optional[int] = Field(None, description="Number of cache hits (Redis only).")
    keyspace_misses: Optional[int] = Field(None, description="Number of cache misses (Redis only).")

class CircuitBreakerStatsResponse(BaseModel):
    name: str = Field(..., description="Name of the circuit breaker.")
    state: str = Field(..., description="Current state of the circuit breaker.")
    failure_count: int = Field(..., description="Current failure count.")
    success_count: int = Field(..., description="Current success count.")
    total_calls: int = Field(..., description="Total number of calls.")
    total_failures: int = Field(..., description="Total number of failures.")
    total_successes: int = Field(..., description="Total number of successes.")
    failure_threshold: int = Field(..., description="Failure threshold for opening circuit.")
    recovery_timeout: int = Field(..., description="Recovery timeout in seconds.")

class DeduplicationRequest(BaseModel):
    """Schema para requisição de desduplicação."""
    artifact_type: str = Field(..., description="Tipo de artefato (epic, feature, user_story, task, test_case)")
    artifact_ids: List[int] = Field(..., description="Lista de IDs dos artefatos a serem verificados")
    language: str = Field(default="pt", description="Idioma para processamento")

class DeduplicationResponse(BaseModel):
    """Schema para resposta de desduplicação."""
    status: str = Field(..., description="Status da operação")
    task_id: str = Field(..., description="ID da task Celery")
    message: str = Field(..., description="Mensagem descritiva")
    artifact_type: str = Field(..., description="Tipo de artefato processado")
    artifact_count: int = Field(..., description="Número de artefatos processados")

# --- SCHEMAS UNIFICADOS DA API_PYTHON_V2.2 ---

class PlatformEnum(str, enum.Enum):
    azure = "azure"
    jira = "jira"

class LLMConfig(BaseModel):
    llm: Optional[str] = Field("openai", description="LLM a ser usada (openai ou gemini).")
    model: Optional[str] = Field(None, description="Modelo da LLM a ser usado.")
    temperature: Optional[float] = Field(0.7, description="Temperatura para geração de texto (0.0 a 1.0).")
    max_tokens: Optional[int] = Field(None, description="Número máximo de tokens a serem gerados. Se não especificado, será usado o limite padrão baseado no tipo de tarefa.")
    top_p: Optional[float] = Field(None, description="Top P para amostragem de nucleus (OpenAI).")

    @validator('llm')
    def check_llm_valid(cls, value):
        if value not in ["openai", "gemini"]:
            raise ValueError("LLM deve ser 'openai' ou 'gemini'")
        return value

    @validator('temperature')
    def check_temperature_range(cls, value):
        if value is not None and (value < 0.0 or value > 1.0):
            raise ValueError("Temperatura deve estar entre 0.0 e 1.0")
        return value

    @validator('top_p')
    def check_top_p_valid(cls, value):
        if value is not None and (value < 0.0 or value > 1.0):
            raise ValueError("Top P deve estar entre 0.0 e 1.0")
        return value

class TaskTypeEnum(str, enum.Enum):
    EPIC = "epic"
    FEATURE = "feature"
    USER_STORY = "user_story"
    TASK = "task"
    BUG = "bug"
    ISSUE = "issue"
    PBI = "pbi"
    TEST_CASE = 'test_case'
    WBS = "wbs"
    AUTOMATION_SCRIPT = "automation_script"
    PROJECT = "project"

class PromptData(BaseModel):
    system: str = Field(..., description="Prompt para definir o papel do sistema.")
    user: str = Field(..., description="Prompt principal do usuário.")
    assistant: str = Field("", description="Exemplo de resposta do assistente (opcional).")
    user_input: str = Field(..., description="Input do usuário a ser injetado no prompt user.")

class GenerationRequest(BaseModel):
    parent: int = Field(..., description="ID do item pai (Épico, Feature, etc.) gerado pelo cliente.")
    parent_type: TaskTypeEnum = Field(..., description="Tipo do artefato pai.")
    task_type: TaskTypeEnum = Field(..., description="Tipo de tarefa a ser gerada (epic, feature, user_story, task, bug, issue, pbi, test_case).")
    user_input: Optional[str] = Field(None, description="Contexto manual para geração do artefato (opcional). Se não fornecido, será construído automaticamente.")
    contexto_extra: Optional[str] = Field(None, description="Instruções especiais do usuário que serão enviadas ao LLM (opcional).")
    platform: PlatformEnum = Field(PlatformEnum.azure, description="Plataforma de destino (azure ou jira). Padrão: azure")
    language: Optional[str] = Field("português", description="Idioma para a resposta da LLM (padrão: português).")
    llm_config: Optional[LLMConfig] = Field(None, description="Configurações da LLM (opcional).")
    work_item_id: Optional[str] = Field(None, description="ID do item de trabalho no Azure DevOps (opcional).")
    parent_board_id: Optional[str] = Field(None, description="ID do quadro pai no Azure DevOps (opcional).")
    type_test: Optional[str] = Field(None, description="Tipo de teste (opcional). Ex: cypress")
    project_id: Optional[str] = Field(None, description="ID do Projeto (UUID) ao qual o artefato pertence (opcional).")

    @validator('language')
    def check_language_valid(cls, value):
        if value not in ["português", "inglês", "espanhol"]:
            raise ValueError("Idioma deve ser 'português', 'inglês' ou 'espanhol'")
        return value

class ReprocessRequest(BaseModel):
    user_input: Optional[str] = Field(None, description="Contexto manual para reprocessamento do artefato (opcional). Se não fornecido, será construído automaticamente.")
    contexto_extra: Optional[str] = Field(None, description="Instruções especiais do usuário que serão enviadas ao LLM (opcional).")
    platform: PlatformEnum = Field(PlatformEnum.azure, description="Plataforma de destino (azure ou jira). Padrão: azure")
    language: Optional[str] = Field("português", description="Idioma para a resposta da LLM (padrão: português).")
    llm_config: Optional[LLMConfig] = Field(None, description="Configurações da LLM (opcional).")
    type_test: Optional[str] = Field(None, description="Tipo de teste (opcional). Ex: cypress")
    work_item_id: Optional[str] = Field(None, description="ID do item de trabalho no Azure DevOps (opcional).")
    parent_board_id: Optional[str] = Field(None, description="ID do quadro pai no Azure DevOps (opcional).")

    @validator('language')
    def check_language_valid(cls, value):
        if value not in ["português", "inglês", "espanhol"]:
            raise ValueError("Idioma deve ser 'português', 'inglês' ou 'espanhol'")
        return value

class GenerationResponse(BaseModel):
    request_id: str = Field(..., description="ID da requisição da API (interno).")
    response: Dict = Field(..., description="Resposta da API (ex: {'status': 'queued'}).")

class GenerationStatusResponse(BaseModel):
    request_id: str = Field(..., description="ID da requisição da API (interno).")
    project_id: Optional[str] = Field(None, description="ID do Projeto (UUID) associado à requisição, se disponível.")
    parent: int = Field(..., description="ID do item pai.")
    task_type: str = Field(..., description="Tipo da tarefa.")
    status: str = Field(..., description="Status da requisição (pending, completed, failed).")
    created_at: datetime = Field(..., description="Data de criação da requisição.")
    processed_at: Optional[datetime] = Field(None, description="Data de processamento da requisição (se completada).")
    artifact_type: str = Field(..., description="Tipo de artefato")
    artifact_id: int = Field(..., description="ID do artefato")
    platform: Optional[PlatformEnum] = Field(None, description="Plataforma de destino (azure ou jira).")

class IndependentCreationRequest(BaseModel):
    project_id: UUID4 = Field(..., description="ID do Projeto (UUID) ao qual o artefato pertence.")
    task_type: TaskTypeEnum = Field(..., description="Tipo de tarefa a ser gerada (epic, feature, user_story, task, etc.).")
    user_input: Optional[str] = Field(None, description="Contexto manual para criação do artefato (opcional). Se não fornecido, será construído automaticamente.")
    contexto_extra: Optional[str] = Field(None, description="Instruções especiais do usuário que serão enviadas ao LLM (opcional).")
    platform: PlatformEnum = Field(PlatformEnum.azure, description="Plataforma de destino (azure ou jira). Padrão: azure")
    language: Optional[str] = Field("português", description="Idioma para a resposta da LLM (padrão: português).")
    parent: Optional[int] = Field(None, description="ID do item pai (opcional para esta rota).") # Opcional
    parent_type: Optional[TaskTypeEnum] = Field(None, description="Tipo do artefato pai (obrigatório se parent ID for fornecido).")
    llm_config: Optional[LLMConfig] = Field(None, description="Configurações da LLM (opcional).")
    work_item_id: Optional[str] = Field(None, description="ID do item de trabalho no Azure DevOps (opcional).")
    parent_board_id: Optional[str] = Field(None, description="ID do quadro pai no Azure DevOps (opcional).")
    type_test: Optional[str] = Field(None, description="Tipo de teste (opcional). Ex: cypress")

    @root_validator(pre=False, skip_on_failure=True)
    def check_parent_type_if_parent_exists(cls, values):
        parent_id = values.get('parent')
        parent_type_value = values.get('parent_type') # Usa o nome correto aqui
        if parent_id is not None and parent_type_value is None:
            raise ValueError('parent_type é obrigatório quando parent ID é fornecido')
        return values

    @validator('language')
    def check_language_valid(cls, value):
        if value not in ["português", "inglês", "espanhol"]:
            raise ValueError("Idioma deve ser 'português', 'inglês' ou 'espanhol'")
        return value

class ReflectionResponse(BaseModel):
    problem: str = Field(..., description="Descrição do problema que o sistema resolve e seu impacto.")
    users: str = Field(..., description="Público-alvo do sistema e seus benefícios.")
    features: List[str] = Field(..., description="Lista de funcionalidades essenciais.")
    challenges: str = Field(..., description="Principais desafios e estratégias de mitigação.")

class EpicResponse(BaseModel):
    title: str = Field(..., description="Título do Épico.")
    description: str = Field(..., description="Descrição detalhada do Épico.")
    tags: List[str] = Field(default_factory=list, description="Lista de tags associadas ao Épico.")
    reflection: Dict[str, Any] = Field(..., description="Reflexão sobre o Épico (perguntas e respostas).")
    summary: Optional[str] = Field(None, description="Resumo conciso do Épico.")

class FeatureResponse(BaseModel):
    title: str = Field(..., description="Título da Feature.")
    description: str = Field(..., description="Descrição detalhada da Feature como texto único rico e informativo.")
    summary: Optional[str] = Field(None)

class UserStoryResponse(BaseModel):
    title: str = Field(..., description="Título da User Story.")
    description: str = Field(..., description="Descrição detalhada da User Story.")
    acceptance_criteria: List[str] = Field(..., description="Critérios de aceite da User Story.")
    priority: str = Field(..., description="Prioridade da User Story.")
    definition_of_done: Optional[List[str]] = Field(None, description="Definition of Done (DoD)")
    definition_of_ready: Optional[List[str]] = Field(None, description="Definition of Ready (DoR)")
    summary: Optional[str] = Field(None)

class TaskResponse(BaseModel):
    title: str = Field(..., description="Título da Task.")
    description: str = Field(..., description="Descrição detalhada da Task.")
    summary: Optional[str] = Field(None)
    estimate: str = Field(..., description="Estimativa de tempo da Task em horas.")
    professional_direction: str = Field(..., description="Direção profissional responsável pela Task (ex: desenvolvedor, QA, DevOps, etc.).")

class BugResponse(BaseModel):
    title: str = Field(..., description="Título do Bug.")
    reproSteps: str = Field(..., description="Passos para reprodução do Bug.")
    systemInfo: str = Field(..., description="Informações do sistema onde o Bug ocorre.")
    tags: List[str] = Field(default_factory=list, description="Lista de tags associadas ao Bug.")

class IssueResponse(BaseModel):
    title: str = Field(..., description="Título da Issue.")
    description: str = Field(..., description="Descrição detalhada da Issue.")
    tags: List[str] = Field(default_factory=list, description="Lista de tags associadas à Issue.")

class PBIResponse(BaseModel):
    title: str = Field(..., description="Título do PBI.")
    description: str = Field(..., description="Descrição detalhada do PBI.")
    tags: List[str] = Field(default_factory=list, description="Lista de tags associadas ao PBI.")

class ActionResponse(BaseModel):
    step: str = Field(..., description="Passo da ação.")
    expected_result: str = Field(..., description="Resultado esperado da ação.")

class TestCaseResponse(BaseModel):
    priority: str = Field(..., description="Prioridade do caso de teste.")
    title: str = Field(..., description="Título do caso de teste")
    gherkin: Dict[str, Any] = Field(..., description="Dados Gherkin do caso de teste.")
    actions: List[ActionResponse] = Field(..., description="Lista de ações do caso de teste.")

class WBSResponse(BaseModel):
    wbs: List[Dict[str, Any]] = Field(..., description="Estrutura da WBS em formato JSON.")

class AutomationScriptResponse(BaseModel):
    script: str = Field(..., description="Script de automação gerado (em formato de comentário).")
