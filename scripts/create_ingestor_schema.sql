-- Script SQL para criar o schema ingestor_api e todas as tabelas
-- Execute este script diretamente no PostgreSQL

-- Criar schema se não existir
CREATE SCHEMA IF NOT EXISTS ingestor_api;

-- Usar o schema
SET search_path TO ingestor_api, public;

-- Tabela: prompt_templates
CREATE TABLE IF NOT EXISTS prompt_templates (
    id SERIAL PRIMARY KEY,
    artifact_type VARCHAR(50) NOT NULL,
    prompt_type VARCHAR(10) NOT NULL,
    content TEXT NOT NULL,
    version VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    language_code VARCHAR(10) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tabela: requests
CREATE TABLE IF NOT EXISTS requests (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR UNIQUE NOT NULL,
    parent INTEGER NOT NULL,
    parent_type VARCHAR(50),
    artifact_type VARCHAR,
    artifact_id INTEGER,
    project_id UUID,
    task_type VARCHAR NOT NULL,
    status VARCHAR DEFAULT 'pending',
    error_message TEXT,
    platform VARCHAR(50),
    team_project_id INTEGER,
    created_by VARCHAR,
    language VARCHAR(10),
    use_anonymization BOOLEAN,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    version INTEGER,
    total_prompt_tokens INTEGER DEFAULT 0,
    total_completion_tokens INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tabela: document_chunks
CREATE TABLE IF NOT EXISTS document_chunks (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR REFERENCES requests(request_id),
    team_project_id INTEGER,
    project_id UUID,
    chunk_index INTEGER,
    chunk_text_original TEXT,
    chunk_text_anonymized TEXT,
    chunk_metadata JSON,
    status VARCHAR(50) DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tabela: epics
CREATE TABLE IF NOT EXISTS epics (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR REFERENCES requests(request_id),
    team_project_id INTEGER,
    enrichment_status VARCHAR(50) DEFAULT 'initial_detection',
    project_id UUID,
    parent INTEGER,
    parent_type VARCHAR(50),
    title VARCHAR NOT NULL,
    description TEXT,
    tags JSON,
    summary TEXT,
    reflection JSON,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: artifact_chunks
CREATE TABLE IF NOT EXISTS artifact_chunks (
    id SERIAL PRIMARY KEY,
    artifact_id INTEGER REFERENCES epics(id),
    artifact_type VARCHAR(50) DEFAULT 'epic',
    chunk_id INTEGER REFERENCES document_chunks(id)
);

-- Tabela: epic_consolidation_temp
CREATE TABLE IF NOT EXISTS epic_consolidation_temp (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR REFERENCES requests(request_id) NOT NULL,
    temp_epic_title VARCHAR NOT NULL,
    temp_epic_description TEXT NOT NULL,
    temp_epic_tags JSON,
    associated_chunk_ids JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE,
    final_epic_id INTEGER REFERENCES epics(id),
    CONSTRAINT unique_temp_epic_per_session UNIQUE (session_id, temp_epic_title)
);

-- Tabela: processing_events
CREATE TABLE IF NOT EXISTS processing_events (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR REFERENCES requests(request_id) NOT NULL,
    related_artifact_type VARCHAR(50),
    related_artifact_id INTEGER,
    event_type VARCHAR(100) NOT NULL,
    event_data JSON,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tabela: features
CREATE TABLE IF NOT EXISTS features (
    id SERIAL PRIMARY KEY,
    parent INTEGER REFERENCES epics(id),
    parent_type VARCHAR(50),
    title VARCHAR NOT NULL,
    project_id UUID,
    description TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    acceptance_criteria TEXT,
    platform VARCHAR(50)
);

-- Tabela: user_stories
CREATE TABLE IF NOT EXISTS user_stories (
    id SERIAL PRIMARY KEY,
    parent INTEGER REFERENCES features(id),
    parent_type VARCHAR(50),
    title VARCHAR NOT NULL,
    project_id UUID,
    description TEXT,
    acceptance_criteria TEXT,
    priority VARCHAR,
    dod TEXT,
    dor TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: tasks
CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    parent INTEGER REFERENCES user_stories(id),
    parent_type VARCHAR(50),
    title VARCHAR NOT NULL,
    project_id UUID,
    description TEXT,
    estimate VARCHAR,
    professional_direction VARCHAR(100),
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: bugs
CREATE TABLE IF NOT EXISTS bugs (
    id SERIAL PRIMARY KEY,
    issue_id INTEGER REFERENCES issues(id),
    user_story_id INTEGER REFERENCES user_stories(id),
    title VARCHAR NOT NULL,
    project_id UUID,
    repro_steps TEXT,
    system_info TEXT,
    tags JSON,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: issues
CREATE TABLE IF NOT EXISTS issues (
    id SERIAL PRIMARY KEY,
    user_story_id INTEGER REFERENCES user_stories(id),
    title VARCHAR NOT NULL,
    project_id UUID,
    description TEXT,
    tags JSON,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: pbis
CREATE TABLE IF NOT EXISTS pbis (
    id SERIAL PRIMARY KEY,
    feature_id INTEGER REFERENCES features(id),
    title VARCHAR NOT NULL,
    project_id UUID,
    description TEXT,
    tags JSON,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: test_cases
CREATE TABLE IF NOT EXISTS test_cases (
    id SERIAL PRIMARY KEY,
    parent INTEGER REFERENCES user_stories(id),
    parent_type VARCHAR(50),
    title VARCHAR NOT NULL,
    project_id UUID,
    gherkin JSON,
    script TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    priority VARCHAR,
    platform VARCHAR(50)
);

-- Tabela: actions
CREATE TABLE IF NOT EXISTS actions (
    id SERIAL PRIMARY KEY,
    test_case_id INTEGER REFERENCES test_cases(id),
    step TEXT,
    expected_result TEXT,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    platform VARCHAR(50)
);

-- Tabela: wbs
CREATE TABLE IF NOT EXISTS wbs (
    id SERIAL PRIMARY KEY,
    parent INTEGER REFERENCES epics(id),
    parent_type VARCHAR(50),
    project_id UUID,
    wbs JSON,
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    feedback TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    summary TEXT,
    reflection JSON,
    work_item_id VARCHAR,
    parent_board_id VARCHAR,
    platform VARCHAR(50)
);

-- Criar índices para performance
CREATE INDEX IF NOT EXISTS idx_requests_project_id ON requests(project_id);
CREATE INDEX IF NOT EXISTS idx_requests_team_project_id ON requests(team_project_id);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_requests_task_type ON requests(task_type);

CREATE INDEX IF NOT EXISTS idx_epics_project_id ON epics(project_id);
CREATE INDEX IF NOT EXISTS idx_epics_team_project_id ON epics(team_project_id);
CREATE INDEX IF NOT EXISTS idx_epics_session_id ON epics(session_id);

CREATE INDEX IF NOT EXISTS idx_features_project_id ON features(project_id);
CREATE INDEX IF NOT EXISTS idx_features_parent ON features(parent);

CREATE INDEX IF NOT EXISTS idx_user_stories_project_id ON user_stories(project_id);
CREATE INDEX IF NOT EXISTS idx_user_stories_parent ON user_stories(parent);

CREATE INDEX IF NOT EXISTS idx_tasks_project_id ON tasks(project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_parent ON tasks(parent);

CREATE INDEX IF NOT EXISTS idx_document_chunks_project_id ON document_chunks(project_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_team_project_id ON document_chunks(team_project_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_status ON document_chunks(status);

-- Verificar tabelas criadas
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'ingestor_api' 
ORDER BY table_name;
