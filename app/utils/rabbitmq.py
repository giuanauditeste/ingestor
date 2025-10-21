# preprocess_service/app/utils/rabbitmq.py

import pika
import json
import os
from app.utils.logger import setup_logger
from app.core.config import settings

logger = setup_logger(__name__)

class RabbitMQProducer:
    def __init__(self):
        self.connection = None
        self.channel = None

        # Obter configurações do objeto settings importado
        self.host: str = settings.RABBITMQ_HOST
        self.user: str = settings.RABBITMQ_USER
        self.password: str = settings.RABBITMQ_PASSWORD

        self.default_notification_queue: str | None = settings.RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE

        try:
            self._connect()
        except Exception as e:
            logger.error(f"Falha na inicialização do RabbitMQProducer: {e}", exc_info=True)
            raise

    def _connect(self):
        """Estabelece a conexão e o canal com o RabbitMQ."""
        logger.info(f"Tentando conectar RabbitMQ Producer a: {self.host} (porta e vhost default)")
        try:
            if not all([self.host, self.user, self.password]):
                raise ValueError("Configurações de RabbitMQ (host, user, password) não estão completas.")

            credentials = pika.PlainCredentials(self.user, self.password)
            
            parameters = pika.ConnectionParameters(
                host=self.host,
                credentials=credentials,
                heartbeat=600,
                blocked_connection_timeout=300
            )
            
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            logger.info(f"RabbitMQ Producer conectado com sucesso a {self.host}.")

            if self.default_notification_queue:
                try:
                    self.channel.queue_declare(queue=self.default_notification_queue, durable=True)
                    logger.info(f"RabbitMQ Producer: Fila de notificação padrão '{self.default_notification_queue}' declarada/verificada.")
                except Exception as q_declare_err:
                    logger.error(f"Falha ao declarar fila de notificação padrão '{self.default_notification_queue}': {q_declare_err}", exc_info=True)

        except pika.exceptions.AMQPConnectionError as amqp_conn_err:
            logger.error(f"Erro de conexão AMQP com RabbitMQ Producer: {amqp_conn_err} (Host: {self.host})", exc_info=True)
            self.connection = None
            self.channel = None
            raise
        except ValueError as val_err:
            logger.error(f"Erro de configuração do RabbitMQ Producer: {val_err}", exc_info=True)
            self.connection = None
            self.channel = None
            raise
        except Exception as e_general:
            logger.error(f"Erro geral inesperado ao conectar RabbitMQ Producer: {e_general} (Host: {self.host})", exc_info=True)
            self.connection = None
            self.channel = None
            raise

    def _ensure_connection(self):
        """Garante que há uma conexão e canal abertos, tenta reconectar se necessário."""
        if not self.connection or self.connection.is_closed or \
           not self.channel or self.channel.is_closed:
            logger.warning("Conexão/Canal RabbitMQ não ativa. Tentando reconectar...")
            self._connect()

    def publish(self, message: dict, queue_name: str):
        """
        Publica uma mensagem em uma fila específica.
        :param message: Dicionário Python a ser enviado como JSON.
        :param queue_name: Nome da fila de destino.
        """
        if not queue_name or not isinstance(queue_name, str):
            logger.error("Erro de publicação RabbitMQ: 'queue_name' deve ser uma string não vazia.")
            raise ValueError("'queue_name' é obrigatório e deve ser uma string para publicação no RabbitMQ.")

        try:
            self._ensure_connection()

            self.channel.queue_declare(queue=queue_name, durable=True)

            self.channel.basic_publish(
                exchange='',
                routing_key=queue_name,
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=pika.spec.PERSISTENT_DELIVERY_MODE,
                    content_type='application/json'
                )
            )
            logger.debug(f"Mensagem publicada com sucesso na fila '{queue_name}': {str(message)[:200]}...")
        except (pika.exceptions.AMQPError, Exception) as e:
            logger.error(f"Falha ao publicar mensagem na fila '{queue_name}': {e}", exc_info=True)
            raise

    def close(self):
        """Fecha o canal e a conexão com o RabbitMQ de forma limpa."""
        try:
            if self.channel and self.channel.is_open:
                self.channel.close()
                logger.info("Canal RabbitMQ Producer fechado.")
            if self.connection and self.connection.is_open:
                self.connection.close()
                logger.info("Conexão RabbitMQ Producer fechada.")
        except Exception as e:
            logger.error(f"Erro ao fechar conexão RabbitMQ Producer: {e}", exc_info=True)

    def __del__(self):
        self.close()
