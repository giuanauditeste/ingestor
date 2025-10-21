-- Script SQL para criar a tabela epic_consolidation_temp
-- Esta tabela armazena temporariamente os épicos brutos detectados antes da consolidação

-- Criar a tabela epic_consolidation_temp
CREATE TABLE IF NOT EXISTS epic_consolidation_temp (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR NOT NULL,
    temp_epic_title VARCHAR NOT NULL,
    temp_epic_description TEXT NOT NULL,
    temp_epic_tags JSON,
    associated_chunk_id INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Índices para melhor performance
    CONSTRAINT fk_epic_consolidation_temp_session_id 
        FOREIGN KEY (session_id) REFERENCES requests(request_id) ON DELETE CASCADE,
    CONSTRAINT fk_epic_consolidation_temp_chunk_id 
        FOREIGN KEY (associated_chunk_id) REFERENCES document_chunks(id) ON DELETE CASCADE
);

-- Criar índices para otimizar consultas
CREATE INDEX IF NOT EXISTS idx_epic_consolidation_temp_session_id 
    ON epic_consolidation_temp(session_id);

CREATE INDEX IF NOT EXISTS idx_epic_consolidation_temp_created_at 
    ON epic_consolidation_temp(created_at);

-- Comentários para documentação
COMMENT ON TABLE epic_consolidation_temp IS 'Tabela temporária para armazenar épicos brutos detectados antes da fase de consolidação';
COMMENT ON COLUMN epic_consolidation_temp.session_id IS 'ID da sessão de processamento (FK para requests)';
COMMENT ON COLUMN epic_consolidation_temp.temp_epic_title IS 'Título do épico bruto detectado';
COMMENT ON COLUMN epic_consolidation_temp.temp_epic_description IS 'Descrição do épico bruto detectado';
COMMENT ON COLUMN epic_consolidation_temp.temp_epic_tags IS 'Tags do épico bruto detectado (formato JSON)';
COMMENT ON COLUMN epic_consolidation_temp.associated_chunk_id IS 'ID do chunk associado (FK para document_chunks)';
COMMENT ON COLUMN epic_consolidation_temp.created_at IS 'Timestamp de criação do registro temporário';
