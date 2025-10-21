# streamlit_app/utils_streamlit/celery_task_sender.py
import os
from dotenv import load_dotenv
import streamlit as st
import logging
from celery import Celery

logger = logging.getLogger(__name__)

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root_dir_from_script = os.path.abspath(os.path.join(current_dir, '..', '..'))
dotenv_path = os.path.join(project_root_dir_from_script, '.env')

if os.path.exists(dotenv_path):
    logger.info(f"Tentando carregar .env para Celery Task Sender de: {dotenv_path}")
    load_dotenv(dotenv_path=dotenv_path, override=True)
else:
    logger.warning(f".env não encontrado em {dotenv_path} para Celery Task Sender.")

CELERY_BROKER_URL_FOR_SENDER = os.getenv("CELERY_BROKER_URL")
DETECTION_TASK_NAME = "preprocess_service.detect_epics_from_document"
TARGET_QUEUE = os.getenv("RABBITMQ_PREPROCESS_TRIGGER_QUEUE", "preprocess_trigger_queue")

if CELERY_BROKER_URL_FOR_SENDER:
    sender_celery_app = Celery('streamlit_sender', broker=CELERY_BROKER_URL_FOR_SENDER)
    logger.info(f"Celery sender app inicializado com broker: {CELERY_BROKER_URL_FOR_SENDER}")
else:
    logger.error("CELERY_BROKER_URL não definido para o sender. Tasks não podem ser enviadas.")
    sender_celery_app = None


def send_detection_trigger_task(
    request_id: str,
    team_project_id: int,
    project_uuid: str,
    text: str,
    language: str,
    perform_anonymization: bool
) -> bool:
    if not sender_celery_app:
        st.error("Aplicação Celery (sender) não inicializada. Verifique CELERY_BROKER_URL.")
        logger.error("send_detection_trigger_task: sender_celery_app é None.")
        return False

    task_args = [
        request_id,
        team_project_id,
        project_uuid,
        text,
        language,
        perform_anonymization
    ]

    try:
        logger.info(f"Tentando enviar task '{DETECTION_TASK_NAME}' para a fila '{TARGET_QUEUE}' com args: {request_id[:8]}...")
        result = sender_celery_app.send_task(
            DETECTION_TASK_NAME,
            args=task_args,
            queue=TARGET_QUEUE,
        )
        logger.info(f"Task Celery enviada via send_task. ID da Task Celery: {result.id}")
        st.success(f"Task de detecção (ID Celery: {result.id}) enviada para processamento com Request ID: {request_id}")
        return True
    except Exception as e:
        st.error(f"Erro ao enviar task para Celery via send_task: {e}")
        logger.error(f"send_detection_trigger_task: Erro ao chamar send_task: {e}", exc_info=True)
        return False
