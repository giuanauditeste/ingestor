# streamlit_app/utils_streamlit/db_interface.py

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session as SQLAlchemySessionType
from typing import Optional, List, Dict, Any
import streamlit as st
import json
from contextlib import contextmanager

dotenv_path = os.path.join(os.path.dirname(__file__), '..', '.env.streamlit')
if not os.path.exists(dotenv_path):
    dotenv_path = os.path.join(os.path.dirname(__file__), '..', '..', '.env')
load_dotenv(dotenv_path=dotenv_path, override=True)

DATABASE_URL_STR = os.getenv("DATABASE_URL")

if not DATABASE_URL_STR:
    st.error("DATABASE_URL não configurada para a interface Streamlit!")
    engine = None
    SessionLocalStreamlit = None
else:
    try:
        engine = create_engine(DATABASE_URL_STR)
        SessionLocalStreamlit = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    except Exception as e:
        st.error(f"Erro ao conectar ao banco de dados: {e}")
        engine = None
        SessionLocalStreamlit = None


@contextmanager
def get_db_session() -> SQLAlchemySessionType:
    if not SessionLocalStreamlit:
        st.error("Conexão com o banco de dados não inicializada.")
        raise ConnectionError("Database session could not be created.")
    
    db = SessionLocalStreamlit()
    try:
        # Configurar o schema padrão para ingestor_api
        db.execute(text("SET search_path TO ingestor_api, public;"))
        db.commit()  # Commit para aplicar a configuração
        yield db
    except Exception as e:
        st.error(f"Erro na sessão do banco de dados: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def get_preprocessing_request_details(request_id: str) -> Optional[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query = text("""
                SELECT request_id, team_project_id, project_id, status, created_at, updated_at, error_message
                FROM requests
                WHERE request_id = :req_id
            """)
            result = db.execute(query, {"req_id": request_id}).mappings().first()
            return dict(result) if result else None
        except Exception as e:
            st.error(f"Erro ao buscar detalhes da requisição '{request_id}': {e}")
            return None


def get_document_chunks_for_request(request_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query_str = """
                SELECT id, chunk_index, chunk_text_original, status, error_message, created_at, updated_at,
                       chunk_text_anonymized
                FROM document_chunks
                WHERE session_id = :req_id
                ORDER BY chunk_index
                LIMIT :lim
            """
            query = text(query_str)
            results = db.execute(query, {"req_id": request_id, "lim": limit}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar chunks para a requisição '{request_id}': {e}")
            return []


def get_epics_for_request(request_id: str) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query = text("""
                SELECT id, title, description, tags, version, enrichment_status,
                       prompt_tokens, completion_tokens, created_at, updated_at, team_project_id, project_id as project_uuid, feedback
                FROM epics
                WHERE session_id = :req_id AND is_active = true
                ORDER BY id
            """)
            results = db.execute(query, {"req_id": request_id}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar épicos para a requisição '{request_id}': {e}")
            return []

def get_epics_by_project_id(team_project_id: int) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            # Busca a versão mais recente de cada épico para o projeto
            query = text("""
                SELECT e.id, e.title, e.description, e.tags, e.version, e.enrichment_status
                FROM epics e
                INNER JOIN (
                    SELECT title, MAX(version) as max_version
                    FROM epics
                    WHERE team_project_id = :proj_id
                    GROUP BY title
                ) as latest ON e.title = latest.title AND e.version = latest.max_version
                WHERE e.team_project_id = :proj_id AND e.is_active = true
                ORDER BY e.id;
            """)
            results = db.execute(query, {"proj_id": team_project_id}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar épicos para o projeto '{team_project_id}': {e}")
            return []

def get_features_for_epic(epic_id: int) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query = text("""
                SELECT id, title, description, version
                FROM features
                WHERE parent = :epic_id AND is_active = true
                ORDER BY id
            """)
            results = db.execute(query, {"epic_id": epic_id}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar features para o épico '{epic_id}': {e}")
            return []

def get_user_stories_for_feature(feature_id: int) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query = text("""
                SELECT id, title, description, acceptance_criteria, priority, version
                FROM user_stories
                WHERE parent = :feature_id AND is_active = true
                ORDER BY id
            """)
            results = db.execute(query, {"feature_id": feature_id}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar user stories para a feature '{feature_id}': {e}")
            return []

def get_tasks_for_user_story(user_story_id: int) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            query = text("""
                SELECT id, title, description, estimate, professional_direction, version
                FROM tasks
                WHERE parent = :user_story_id AND is_active = true
                ORDER BY id
            """)
            results = db.execute(query, {"user_story_id": user_story_id}).mappings().all()
            return [dict(row) for row in results]
        except Exception as e:
            st.error(f"Erro ao buscar tasks para a user story '{user_story_id}': {e}")
            return []


def get_processing_events(
    request_id: str,
    related_artifact_type: Optional[str] = None,
    related_artifact_id: Optional[int] = None,
    limit: int = 100
) -> List[Dict[str, Any]]:
    with get_db_session() as db:
        try:
            params = {"req_id": request_id, "lim": limit}
            conditions = ["request_id = :req_id"]

            if related_artifact_type:
                conditions.append("related_artifact_type = :art_type")
                params["art_type"] = related_artifact_type
            if related_artifact_id is not None:
                conditions.append("related_artifact_id = :art_id")
                params["art_id"] = related_artifact_id
            
            where_clause = " AND ".join(conditions)

            query_str = f"""
                SELECT id, request_id, related_artifact_type, related_artifact_id,
                       event_type, event_data, created_at
                FROM processing_events
                WHERE {where_clause} -- where_clause é "request_id = :req_id"
                ORDER BY created_at ASC -- Mostrar eventos na ordem em que aconteceram
                LIMIT :lim
            """
            query = text(query_str)
            results = db.execute(query, params).mappings().all()

            processed_results = []
            for row_map in results:
                row_dict = dict(row_map)
                event_data_raw = row_dict.get("event_data")
                if isinstance(event_data_raw, str):
                    try:
                        row_dict["event_data_parsed"] = json.loads(event_data_raw)
                    except json.JSONDecodeError:
                        row_dict["event_data_parsed"] = event_data_raw
                elif isinstance(event_data_raw, (dict, list)):
                     row_dict["event_data_parsed"] = event_data_raw
                else:
                    row_dict["event_data_parsed"] = str(event_data_raw)

                processed_results.append(row_dict)
            return processed_results
        except Exception as e:
            st.error(f"Erro ao buscar eventos de processamento para '{request_id}': {e}")
            return []
