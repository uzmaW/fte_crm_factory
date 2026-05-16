"""
Kafka Message Processor Worker
- Consumes messages from fte.tickets.incoming topic
- Invokes the Customer Success Agent
- Publishes escalations and metrics to their respective topics
- Routes failed messages to Dead Letter Queue (DLQ)
"""
from __future__ import annotations

import asyncio
import json
import signal
import structlog
from typing import Optional

logger = structlog.get_logger(__name__)

_running = True


def _handle_shutdown(sig, frame):
    global _running
    logger.info("worker_shutdown_signal", signal=sig)
    _running = False


async def run_worker():
    """Main worker loop: consume Kafka → process → publish results."""
    from production.config import get_settings
    settings = get_settings()

    try:
        from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
    except ImportError:
        logger.error("aiokafka_not_installed", hint="pip install aiokafka")
        return

    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    producer = AIOKafkaProducer(bootstrap_servers=settings.kafka_bootstrap_servers)
    consumer = AIOKafkaConsumer(
        settings.kafka_topic_incoming,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_consumer_group,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        max_poll_records=10,
    )

    await producer.start()
    await consumer.start()
    logger.info("worker_started", topic=settings.kafka_topic_incoming)

    try:
        async for kafka_message in consumer:
            if not _running:
                break

            try:
                raw = json.loads(kafka_message.value.decode("utf-8"))
                await _process_one(raw, producer, settings)
                await consumer.commit()
            except Exception as exc:
                logger.error("worker_message_error", error=str(exc))
                # Send to DLQ
                try:
                    dlq_payload = json.dumps({
                        "original": kafka_message.value.decode("utf-8"),
                        "error": str(exc),
                    }).encode()
                    await producer.send_and_wait(settings.kafka_topic_dlq, dlq_payload)
                except Exception:
                    pass

    finally:
        await consumer.stop()
        await producer.stop()
        logger.info("worker_stopped")


async def _process_one(message: dict, producer, settings) -> None:
    """Process a single normalized message from Kafka."""
    from production.agent.customer_success_agent import process_message

    result = await process_message(message)

    # Publish escalation event
    if result.escalated:
        escalation_event = json.dumps({
            "ticket_id": result.ticket_id,
            "customer_id": result.customer_id,
            "channel": message["channel"],
            "reason": result.escalation_reason,
            "timestamp": asyncio.get_event_loop().time(),
        }).encode()
        await producer.send_and_wait(settings.kafka_topic_escalations, escalation_event)
        logger.info("escalation_published", ticket_id=result.ticket_id)

    # Publish metrics event
    metrics_event = json.dumps({
        "ticket_id": result.ticket_id,
        "channel": message["channel"],
        "latency_ms": result.processing_latency_ms,
        "escalated": result.escalated,
        "sentiment_score": result.sentiment_score,
        "tool_calls": result.tool_calls_made,
    }).encode()
    await producer.send_and_wait(settings.kafka_topic_metrics, metrics_event)


if __name__ == "__main__":
    asyncio.run(run_worker())
