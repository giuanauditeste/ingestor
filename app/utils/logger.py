import logging
from logging.handlers import RotatingFileHandler


def setup_logger(name):
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Evitar adicionar handlers duplicados se o logger já foi configurado
    if not logger.handlers:
        # Handler para escrever em arquivo (como já existe)
        file_handler = RotatingFileHandler(
            'app.log', maxBytes=1024*1024*5, backupCount=5
        )
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Handler para escrever no console (stdout/stderr)
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
        
    return logger
