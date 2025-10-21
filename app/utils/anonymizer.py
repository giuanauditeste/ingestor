# ingestor/app/utils/anonymizer.py

import re
from app.core.config import settings
from app.utils.logger import setup_logger
from typing import List

logger = setup_logger(__name__)

# --- Lista de Permissão (Allowlist) para Termos Técnicos ---
# Mantém termos comuns de tecnologia, métricas e conceitos de projeto intactos.
TECHNICAL_ALLOWLIST: List[str] = [
    # Ferramentas e Plataformas
    "Jira", "Azure DevOps", "GitHub", "Slack", "Teams", "Redis", "Docker", "Kubernetes",
    "PostgreSQL", "pgvector", "Gunicorn", "Uvicorn", "FastAPI", "Poetry", "Celery",
    "Pika", "SQLAlchemy", "Alembic", "Pydantic", "OpenAI", "Streamlit", "Nginx",
    "RabbitMQ", "Application Insights", "Log Analytics", "Grafana", "Prometheus",

    # Tecnologias e Frameworks
    "React", "React Native", "Redux", "Redux Toolkit", "Next.js", "Python", "JavaScript",
    "TypeScript", "HTML", "CSS", "SQL",

    # Conceitos Técnicos e de Negócio
    "API", "API Gateway", "JWT", "OAuth2", "REST", "WebSocket", "CI/CD", "DevOps",
    "Containerização", "Microserviços", "Serveless", "Cloud", "Cloud-native",
    "Scrum", "Agile", "Sprint", "Kanban", "MVP", "KPI", "KPIs", "SLA", "NPS",
    "PII", "LGPD", "GDPR", "SDK", "UI", "UX", "CDN",
]

# Compila a allowlist em um padrão regex para performance.
# O padrão garante que estamos combinando palavras inteiras.
ALLOWLIST_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(term) for term in TECHNICAL_ALLOWLIST) + r")\b",
    re.IGNORECASE
)

# --- Configuração de Regex para Dados Sensíveis (O que REMOVER) ---
REGEX_CONFIG = {
    "EMAIL": {"pattern": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b"), "placeholder": "[EMAIL]"},
    "PHONE_BR": {"pattern": re.compile(r"\b(?:\+?55\s?)?(?:(?:\(?[1-9][1-9]\)?\s?)|(?:[1-9][1-9]\s?))?(?:9\s?)?\d{4}[\s-]?\d{4}\b"), "placeholder": "[TELEFONE]"},
    "CPF_BR": {"pattern": re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "placeholder": "[CPF]"},
    "CNPJ_BR": {"pattern": re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}\/?\d{4}-?\d{2}\b"), "placeholder": "[CNPJ]"},
    "URL_WITH_PASSWORD": {"pattern": re.compile(r"(https?:\/\/[^:]+:[^@]+@)"), "placeholder": "[CREDENCIAIS_URL]"},
    # Heurística para chaves/tokens - string longa alfanumérica.
    "GENERIC_API_KEY": {"pattern": re.compile(r"\b[a-zA-Z0-9-_.]{32,}\b"), "placeholder": "[CHAVE_API]"},
}

def anonymize_text(text: str, language: str = "pt") -> str:
    """
    Função principal e otimizada para anonimizar texto.
    Utiliza uma abordagem híbrida de alta precisão:
    1.  Primeiro, identifica e "protege" termos técnicos de uma lista de permissão.
    2.  Em seguida, aplica regex para remover PII e dados sensíveis do resto do texto.
    Esta abordagem substitui o `spaCy`, evitando a remoção incorreta de contexto técnico.
    """
    if not settings.ANONYMIZATION_ENABLED or not text or not text.strip():
        if not settings.ANONYMIZATION_ENABLED:
            logger.debug("Anonimização desabilitada via settings.ANONYMIZATION_ENABLED.")
        return text

    logger.debug(f"Iniciando anonimização híbrida para texto (idioma: {language}).")

    # Passo 1: Proteger os termos da allowlist
    # Substituímos temporariamente os termos técnicos por placeholders únicos e seguros
    # que não serão afetados pelo regex de PII.
    protected_terms = {}
    placeholder_index = 0

    def protect_match(match):
        nonlocal placeholder_index
        term = match.group(0)
        placeholder = f"__PROTECTED_{placeholder_index}__"
        protected_terms[placeholder] = term
        placeholder_index += 1
        return placeholder

    protected_text = ALLOWLIST_PATTERN.sub(protect_match, text)

    # Passo 2: Aplicar Regex para PII no texto "protegido"
    anonymized_text = protected_text
    for config in REGEX_CONFIG.values():
        anonymized_text = config["pattern"].sub(config["placeholder"], anonymized_text)

    # Passo 3: Restaurar os termos protegidos
    # Revertemos os placeholders para seus valores originais.
    final_text = anonymized_text
    for placeholder, term in protected_terms.items():
        final_text = final_text.replace(placeholder, term)

    if final_text != text:
        logger.info("Processo de anonimização híbrida concluído. O texto foi modificado.")
    else:
        logger.debug("Nenhuma modificação realizada pela anonimização híbrida.")

    return final_text
