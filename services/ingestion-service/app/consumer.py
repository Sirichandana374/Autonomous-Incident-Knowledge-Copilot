"""RabbitMQ consumer with retry and Dead-Letter Queue (DLQ) for document ingestion."""

import json
import logging
import threading
import time
from uuid import UUID

import pika

from app.processor import process_document
from shared.database.base import SessionLocal
from shared.utilities.config import get_settings
from shared.utilities.logging import correlation_id_ctx

logger = logging.getLogger("ingestion-consumer")

MAX_RETRIES = 3


def _setup_queues(channel: pika.adapters.blocking_connection.BlockingChannel) -> None:
    channel.exchange_declare(exchange="document.events", exchange_type="topic", durable=True)
    channel.exchange_declare(exchange="document.dlx", exchange_type="direct", durable=True)

    channel.queue_declare(queue="document.dlq", durable=True)
    channel.queue_bind(queue="document.dlq", exchange="document.dlx", routing_key="document.failed")

    channel.queue_declare(
        queue="document.ingestion",
        durable=True,
        arguments={
            "x-dead-letter-exchange": "document.dlx",
            "x-dead-letter-routing-key": "document.failed",
        },
    )
    channel.queue_bind(
        queue="document.ingestion",
        exchange="document.events",
        routing_key="document.uploaded",
    )


def _handle_message(ch, method, properties, body: bytes) -> None:
    payload = json.loads(body.decode("utf-8"))
    doc_id = UUID(payload["document_id"])
    corr_id = payload.get("correlation_id", "-")
    headers = dict(properties.headers or {})
    retry_count = int(headers.get("x-retry-count", 0))

    token = correlation_id_ctx.set(corr_id)
    try:
        with SessionLocal() as db:
            process_document(db, doc_id)
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception:
        if retry_count < MAX_RETRIES:
            next_retry = retry_count + 1
            logger.warning("Retrying document %s (%d/%d)", doc_id, next_retry, MAX_RETRIES)
            ch.basic_publish(
                exchange="document.events",
                routing_key="document.uploaded",
                body=body,
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    headers={"x-retry-count": next_retry},
                ),
            )
            ch.basic_ack(delivery_tag=method.delivery_tag)
        else:
            logger.error("Sending document %s to DLQ after %d retries", doc_id, MAX_RETRIES)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    finally:
        correlation_id_ctx.reset(token)


def start_consumer_loop(stop_event: threading.Event) -> None:
    """Run RabbitMQ consumer loop with automatic reconnect."""
    settings = get_settings()
    while not stop_event.is_set():
        try:
            params = pika.URLParameters(settings.rabbitmq_url)
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            _setup_queues(channel)
            channel.basic_qos(prefetch_count=2)
            channel.basic_consume(queue="document.ingestion", on_message_callback=_handle_message)
            logger.info("RabbitMQ ingestion consumer connected.")
            while not stop_event.is_set():
                connection.process_data_events(time_limit=1)
            connection.close()
        except Exception as exc:
            logger.warning("RabbitMQ consumer disconnected (%s); retrying in 5s", exc)
            time.sleep(5)
