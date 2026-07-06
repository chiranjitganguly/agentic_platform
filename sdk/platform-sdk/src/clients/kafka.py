"""Async Kafka producer/consumer abstractions for durable event streaming.

Built on aiokafka (a genuine asyncio Kafka driver), not kafka-python
(which is synchronous and would block the event loop if awaited from
inside `async def` methods).

Provides:
- EventProducer: publish typed BaseEvent instances or raw payloads
- EventConsumer: subscribe with an async handler, automatic retries
  with exponential backoff, and dead-letter queue routing on exhaustion
- KafkaClient: thin facade combining both, matching the shape of the
  other platform-sdk clients (initialize/close lifecycle)
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.errors import KafkaError

from platform_sdk.config import Settings
from platform_sdk.events.schemas import BaseEvent, DeadLetterEvent, EventEnvelope
from platform_sdk.logging import get_logger

logger = get_logger(__name__)

# Default dead-letter topic suffix. A message published to "agent.events"
# that exhausts retries is dead-lettered to "agent.events.dlq".
DLQ_SUFFIX = ".dlq"

# Header keys used to carry envelope metadata alongside the JSON payload,
# so consumers can inspect retry/tracing info without deserializing the body.
HEADER_EVENT_ID = "event_id"
HEADER_EVENT_TYPE = "event_type"
HEADER_RETRY_COUNT = "retry_count"
HEADER_CORRELATION_ID = "correlation_id"

MessageHandler = Callable[[dict[str, Any], EventEnvelope], Awaitable[None]]


class RetryPolicy:
    """Exponential backoff retry policy for consumer message handling."""

    def __init__(
        self,
        max_retries: int = 3,
        initial_delay_seconds: float = 1.0,
        backoff_coefficient: float = 2.0,
        max_delay_seconds: float = 30.0,
    ) -> None:
        """Initialize retry policy.

        Args:
            max_retries: Maximum number of handler retry attempts before dead-lettering
            initial_delay_seconds: Delay before the first retry
            backoff_coefficient: Multiplier applied to the delay after each attempt
            max_delay_seconds: Upper bound on the backoff delay
        """
        self.max_retries = max_retries
        self.initial_delay_seconds = initial_delay_seconds
        self.backoff_coefficient = backoff_coefficient
        self.max_delay_seconds = max_delay_seconds

    def delay_for_attempt(self, attempt: int) -> float:
        """Compute the backoff delay for a given attempt number (0-indexed)."""
        delay = self.initial_delay_seconds * (self.backoff_coefficient**attempt)
        return min(delay, self.max_delay_seconds)


class EventProducer:
    """Async Kafka producer for publishing typed events or raw payloads."""

    def __init__(self, settings: Settings) -> None:
        """Initialize the producer.

        Args:
            settings: Platform settings (used for bootstrap servers)
        """
        self.settings = settings
        self._producer: Optional[AIOKafkaProducer] = None

    async def start(self) -> None:
        """Start the underlying Kafka producer connection."""
        if self._producer is not None:
            return

        self._producer = AIOKafkaProducer(
            bootstrap_servers=",".join(self.settings.kafka_bootstrap_servers),
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k is not None else None,
            enable_idempotence=True,
            acks="all",
        )
        await self._producer.start()
        logger.info("Kafka producer started", bootstrap_servers=self.settings.kafka_bootstrap_servers)

    async def stop(self) -> None:
        """Stop the underlying Kafka producer connection."""
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None
            logger.info("Kafka producer stopped")

    async def publish_event(
        self,
        topic: str,
        event: BaseEvent,
        source: str,
        key: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Publish a typed domain event to a topic.

        Args:
            topic: Destination Kafka topic
            event: Event instance (subclass of BaseEvent)
            source: Name of the publishing service, recorded on the envelope
            key: Optional partition key (defaults to the event ID for even distribution)
            correlation_id: Optional correlation ID for distributed tracing
        """
        envelope = event.envelope(source=source, correlation_id=correlation_id)
        payload = event.model_dump(mode="json")
        await self._publish_raw(topic, payload, envelope, key=key or envelope.event_id)

    async def publish_raw(
        self,
        topic: str,
        payload: dict[str, Any],
        event_type: str,
        source: str,
        key: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Publish a raw dict payload without a typed BaseEvent subclass.

        Args:
            topic: Destination Kafka topic
            payload: Raw JSON-serializable event data
            event_type: Event type string recorded on the envelope
            source: Name of the publishing service
            key: Optional partition key
            correlation_id: Optional correlation ID for distributed tracing
        """
        envelope = EventEnvelope(event_type=event_type, source=source, correlation_id=correlation_id)
        await self._publish_raw(topic, payload, envelope, key=key or envelope.event_id)

    async def _publish_raw(
        self,
        topic: str,
        payload: dict[str, Any],
        envelope: EventEnvelope,
        key: Optional[str],
    ) -> None:
        """Send a payload + envelope to Kafka with envelope metadata as headers."""
        if self._producer is None:
            raise RuntimeError("EventProducer.start() must be called before publishing")

        headers = [
            (HEADER_EVENT_ID, envelope.event_id.encode("utf-8")),
            (HEADER_EVENT_TYPE, envelope.event_type.encode("utf-8")),
            (HEADER_RETRY_COUNT, str(envelope.retry_count).encode("utf-8")),
        ]
        if envelope.correlation_id:
            headers.append((HEADER_CORRELATION_ID, envelope.correlation_id.encode("utf-8")))

        try:
            await self._producer.send_and_wait(topic, value=payload, key=key, headers=headers)
            logger.info(
                "Event published",
                topic=topic,
                event_type=envelope.event_type,
                event_id=envelope.event_id,
            )
        except KafkaError as e:
            logger.error(
                "Failed to publish event",
                topic=topic,
                event_type=envelope.event_type,
                event_id=envelope.event_id,
                error=str(e),
            )
            raise


class EventConsumer:
    """Async Kafka consumer with retry handling and dead-letter routing.

    Wraps a user-supplied async handler. If the handler raises, the
    message is retried up to `retry_policy.max_retries` times with
    exponential backoff. If retries are exhausted, the message is
    published to `{topic}.dlq` wrapped in a DeadLetterEvent, and
    consumption continues (a poison message never blocks the partition).
    """

    def __init__(
        self,
        settings: Settings,
        topics: list[str],
        group_id: str,
        handler: MessageHandler,
        retry_policy: Optional[RetryPolicy] = None,
        dlq_producer: Optional[EventProducer] = None,
    ) -> None:
        """Initialize the consumer.

        Args:
            settings: Platform settings (used for bootstrap servers)
            topics: List of topics to subscribe to
            group_id: Kafka consumer group ID
            handler: Async callback invoked with (payload, envelope) for each message
            retry_policy: Retry policy for handler failures (defaults to 3 retries)
            dlq_producer: Producer used to publish dead-lettered messages. If not
                provided, one is created and owned by this consumer.
        """
        self.settings = settings
        self.topics = topics
        self.group_id = group_id
        self.handler = handler
        self.retry_policy = retry_policy or RetryPolicy()

        self._consumer: Optional[AIOKafkaConsumer] = None
        self._dlq_producer = dlq_producer
        self._owns_dlq_producer = dlq_producer is None
        self._consume_task: Optional[asyncio.Task[None]] = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        """Start the consumer and the background consume loop."""
        self._consumer = AIOKafkaConsumer(
            *self.topics,
            bootstrap_servers=",".join(self.settings.kafka_bootstrap_servers),
            group_id=self.group_id,
            auto_offset_reset=self.settings.kafka_auto_offset_reset,
            enable_auto_commit=False,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")) if v else None,
            max_poll_records=self.settings.kafka_max_poll_records,
        )
        await self._consumer.start()

        if self._dlq_producer is None:
            self._dlq_producer = EventProducer(self.settings)
        if self._owns_dlq_producer:
            await self._dlq_producer.start()

        self._stopping.clear()
        self._consume_task = asyncio.create_task(self._consume_loop())

        logger.info(
            "Kafka consumer started",
            topics=self.topics,
            group_id=self.group_id,
        )

    async def stop(self) -> None:
        """Stop the consume loop and close connections."""
        self._stopping.set()

        if self._consume_task is not None:
            try:
                await asyncio.wait_for(self._consume_task, timeout=30.0)
            except asyncio.TimeoutError:
                self._consume_task.cancel()
            self._consume_task = None

        if self._consumer is not None:
            await self._consumer.stop()
            self._consumer = None

        if self._owns_dlq_producer and self._dlq_producer is not None:
            await self._dlq_producer.stop()

        logger.info("Kafka consumer stopped", topics=self.topics, group_id=self.group_id)

    async def _consume_loop(self) -> None:
        """Poll for messages and dispatch them to the handler until stopped."""
        assert self._consumer is not None

        while not self._stopping.is_set():
            try:
                batch = await self._consumer.getmany(timeout_ms=1000, max_records=100)
            except KafkaError as e:
                logger.error("Kafka poll failed", error=str(e), group_id=self.group_id)
                await asyncio.sleep(1.0)
                continue

            for topic_partition, messages in batch.items():
                for message in messages:
                    await self._handle_message(topic_partition.topic, message)
                    await self._consumer.commit()

    async def _handle_message(self, topic: str, message: Any) -> None:
        """Process a single message with retries, dead-lettering on exhaustion."""
        envelope = self._envelope_from_headers(message)
        payload = message.value or {}

        for attempt in range(self.retry_policy.max_retries + 1):
            try:
                await self.handler(payload, envelope)
                return
            except Exception as e:  # noqa: BLE001 - any handler failure must be retried/DLQ'd
                envelope.retry_count = attempt + 1
                if attempt < self.retry_policy.max_retries:
                    delay = self.retry_policy.delay_for_attempt(attempt)
                    logger.warning(
                        "Event handler failed, retrying",
                        topic=topic,
                        event_id=envelope.event_id,
                        attempt=attempt + 1,
                        max_retries=self.retry_policy.max_retries,
                        delay_seconds=delay,
                        error=str(e),
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "Event handler failed after all retries, sending to DLQ",
                        topic=topic,
                        event_id=envelope.event_id,
                        retries=envelope.retry_count,
                        error=str(e),
                    )
                    await self._send_to_dlq(topic, payload, envelope, str(e))
                    return

    async def _send_to_dlq(
        self,
        topic: str,
        payload: dict[str, Any],
        envelope: EventEnvelope,
        failure_reason: str,
    ) -> None:
        """Publish an exhausted message to its dead-letter topic."""
        assert self._dlq_producer is not None

        dlq_event = DeadLetterEvent(
            original_topic=topic,
            envelope=envelope,
            payload=payload,
            failure_reason=failure_reason,
            retry_count=envelope.retry_count,
        )
        dlq_topic = f"{topic}{DLQ_SUFFIX}"

        try:
            await self._dlq_producer.publish_raw(
                dlq_topic,
                dlq_event.model_dump(mode="json"),
                event_type="dlq.message",
                source="kafka-consumer",
                key=envelope.event_id,
                correlation_id=envelope.correlation_id,
            )
        except KafkaError as e:
            # If we can't even reach the DLQ, log loudly; the message is
            # committed regardless so a broken DLQ topic never wedges the
            # main consumer. Operators must alert on this log line.
            logger.error(
                "Failed to publish to dead-letter queue; message dropped",
                dlq_topic=dlq_topic,
                event_id=envelope.event_id,
                error=str(e),
            )

    @staticmethod
    def _envelope_from_headers(message: Any) -> EventEnvelope:
        """Reconstruct an EventEnvelope from Kafka message headers."""
        headers = dict(message.headers or [])

        def _decode(key: str) -> Optional[str]:
            value = headers.get(key)
            return value.decode("utf-8") if value is not None else None

        event_id = _decode(HEADER_EVENT_ID) or "unknown"
        event_type = _decode(HEADER_EVENT_TYPE) or "unknown"
        retry_count = int(_decode(HEADER_RETRY_COUNT) or "0")
        correlation_id = _decode(HEADER_CORRELATION_ID)

        return EventEnvelope(
            event_id=event_id,
            event_type=event_type,
            source="unknown",
            timestamp=datetime.now(timezone.utc).isoformat(),
            correlation_id=correlation_id,
            retry_count=retry_count,
        )


class KafkaClient:
    """Facade combining producer and consumer lifecycle management.

    Matches the initialize()/close() shape of the other platform-sdk
    clients (PostgreSQLPool, RedisClient, TemporalClient) so it can be
    wired into a service's startup/shutdown lifecycle uniformly.
    """

    def __init__(self, settings: Settings) -> None:
        """Initialize the Kafka client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.producer = EventProducer(settings)
        self._consumers: list[EventConsumer] = []

    async def initialize(self) -> None:
        """Start the producer. Consumers are started individually via consume()."""
        await self.producer.start()

    async def close(self) -> None:
        """Stop the producer and any consumers created via consume()."""
        for consumer in self._consumers:
            await consumer.stop()
        self._consumers.clear()
        await self.producer.stop()

    async def publish(
        self,
        topic: str,
        event: BaseEvent,
        source: str,
        key: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Publish a typed event. See EventProducer.publish_event."""
        await self.producer.publish_event(topic, event, source, key=key, correlation_id=correlation_id)

    def consume(
        self,
        topics: list[str],
        group_id: str,
        handler: MessageHandler,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> EventConsumer:
        """Create (but do not start) a managed consumer.

        The returned consumer is tracked so `close()` stops it too. Call
        `await consumer.start()` to begin consuming.

        Args:
            topics: Topics to subscribe to
            group_id: Kafka consumer group ID
            handler: Async callback invoked per message
            retry_policy: Optional retry policy override

        Returns:
            An EventConsumer instance, not yet started
        """
        consumer = EventConsumer(
            self.settings,
            topics=topics,
            group_id=group_id,
            handler=handler,
            retry_policy=retry_policy,
            dlq_producer=self.producer,
        )
        self._consumers.append(consumer)
        return consumer

    async def health_check(self) -> bool:
        """Check Kafka connectivity by starting a throwaway producer.

        Returns:
            True if Kafka is accessible, False otherwise
        """
        temp_producer = AIOKafkaProducer(bootstrap_servers=",".join(self.settings.kafka_bootstrap_servers))
        try:
            await temp_producer.start()
            return True
        except KafkaError as e:
            logger.error("Kafka health check failed", error=str(e))
            return False
        finally:
            await temp_producer.stop()


__all__ = [
    "KafkaClient",
    "EventProducer",
    "EventConsumer",
    "RetryPolicy",
    "DLQ_SUFFIX",
]
