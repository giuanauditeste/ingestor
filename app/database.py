from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from .models import Base
from dotenv import load_dotenv
import os
import logging

logger = logging.getLogger(__name__)

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    logger.error("Variável de ambiente DATABASE_URL não configurada.")
    raise ValueError("DATABASE_URL environment variable not set")

# Adicionar search_path à URL se não estiver presente
if "search_path" not in DATABASE_URL:
    if "?" in DATABASE_URL:
        DATABASE_URL += "&options=-csearch_path=ingestor_api,public"
    else:
        DATABASE_URL += "?options=-csearch_path=ingestor_api,public"

print(f"Using database: {DATABASE_URL}")

engine = create_engine(DATABASE_URL, connect_args={"options": "-c statement_timeout=5000 -c search_path=ingestor_api,public"})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        # Configurar o schema padrão para ingestor_api
        db.execute(text("SET search_path TO ingestor_api, public;"))
        db.commit()  # Commit para aplicar a configuração
        yield db
    finally:
        db.close()


# def create_tables():
#     Base.metadata.create_all(bind=engine)
