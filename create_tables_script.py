# create_tables_script.py
import sys
import os
import logging

# --- Adicionar a raiz do projeto ao sys.path ---
try:
    project_root = os.path.abspath(os.path.dirname(__file__))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    print(f"Adicionado ao sys.path: {project_root}")
except Exception as e_sys_path:
    print(f"Erro ao modificar sys.path: {e_sys_path}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger_script = logging.getLogger("CREATE_TABLES_SCRIPT")

try:
    from app.core.config import settings # Para obter DATABASE_URL
    from app.database import Base, engine # Importar Base e engine
    from sqlalchemy import text # Para executar DROP TYPE se necessário

    # Importar todos os modelos para que sejam registrados no Base.metadata
    from app.models import (
        PreprocessingRequest, DocumentChunk, Epic, ArtifactChunk, PromptTemplate, ProcessingEvent,
        Feature, UserStory, Task, Bug, Issue, PBI, Request, TestCase, Action, WBS
    )
    # Todos os modelos do ingestor unificado

except ImportError as e_import:
    logger_script.error(f"Falha ao importar módulos necessários: {e_import}", exc_info=True)
    sys.exit(1)

def drop_existing_enum_types(db_engine):
    """
    Tenta dropar os tipos ENUM que serão recriados pelo SQLAlchemy,
    se eles existirem. Isso é necessário se você estiver recriando tudo do zero
    e os tipos já foram criados por execuções anteriores.
    """
    enum_types_to_drop = [
        "preprocessing_status_enum", # Ou o nome que você usou no DB, ex: preprocessing_status_enum_v2
        "chunk_status_enum",         # Ou chunk_status_enum_v2
        "epic_enrichment_status_enum", # Ou epic_enrichment_status_enum_v2
        "artifact_type_enum",
        "prompt_type_enum"
    ]
    with db_engine.connect() as connection:
        for enum_name in enum_types_to_drop:
            try:
                connection.execute(text(f"DROP TYPE IF EXISTS {enum_name} CASCADE;"))
                logger_script.info(f"Tipo ENUM '{enum_name}' dropado (se existia).")
            except Exception as e_drop:
                logger_script.warning(f"Não foi possível dropar o tipo ENUM '{enum_name}': {e_drop}")
        connection.commit()


def recreate_tables(db_engine):
    """Deleta todas as tabelas conhecidas e as recria."""
    logger_script.info(f"Conectando ao banco de dados: {str(db_engine.url).split('@')[1]}") # Evitar logar senha

    # 1. Dropar todas as tabelas na ordem correta de dependência (ou usar CASCADE)
    # Se você tem FKs, é mais seguro dropar com CASCADE ou na ordem inversa da criação.
    # Base.metadata.drop_all(bind=db_engine) lida com isso, mas pode falhar se houver tipos ENUM.
    # Primeiro, vamos tentar dropar os tipos ENUM que o SQLAlchemy pode tentar recriar.
    
    logger_script.info("Tentando dropar todos os tipos ENUM e tabelas existentes (definidas em Base.metadata)...")
    try:
        # Tentar dropar tabelas primeiro, pode falhar se tipos ENUM estiverem em uso
        Base.metadata.drop_all(bind=db_engine) 
        logger_script.info("Tabelas definidas em Base.metadata dropadas (se existiam).")
    except Exception as e_drop_tables:
        logger_script.warning(f"Aviso ao dropar tabelas (pode ser devido a tipos ENUM em uso): {e_drop_tables}. Tentando dropar ENUMs primeiro.")
        # Se drop_all falhou, pode ser por causa dos ENUMs. Dropar ENUMs e tentar de novo.
        drop_existing_enum_types(db_engine)
        Base.metadata.drop_all(bind=db_engine) # Tentar dropar tabelas novamente
        logger_script.info("Tabelas definidas em Base.metadata dropadas após remover ENUMs.")


    # 2. Criar todas as tabelas
    # Isso também criará os tipos ENUM se eles estiverem definidos nos modelos SQLAlchemy
    # e não existirem no banco (ou create_type=True no SQLEnum).
    logger_script.info("Criando todas as tabelas definidas em Base.metadata...")
    Base.metadata.create_all(bind=db_engine)
    logger_script.info("Todas as tabelas foram criadas com sucesso!")

if __name__ == "__main__":
    # Usar o engine configurado em app.database
    # Certifique-se que DATABASE_URL no seu .env aponta para o banco de dados
    # de teste na nuvem que você quer (re)criar.
    
    # IMPORTANTE: Este script DELETARÁ todas as tabelas definidas nos seus modelos
    # e depois as recriará. FAÇA BACKUP se houver dados importantes.
    confirm = input(
        f"ATENÇÃO: Este script irá DELETAR e RE CRIAR as tabelas do preprocess_service "
        f"no banco de dados: {str(engine.url).split('@')[0]}... . "
        "Isso é IRREVERSÍVEL para os dados dessas tabelas. \nVocê tem certeza que quer continuar? (sim/não): "
    )

    if confirm.lower() == 'sim':
        logger_script.info("Iniciando processo de recriação de tabelas...")
        recreate_tables(engine)
        logger_script.info("Processo concluído.")
        
        logger_script.info("\nLembre-se de popular a tabela 'prompt_templates' com os SQL INSERTs necessários depois disso!")
    else:
        logger_script.info("Operação cancelada pelo usuário.")