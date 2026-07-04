"""Kafka async client for event streaming."""

from typing import Any, Callable, Optional

from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class KafkaClient:
    """Kafka async wrapper for event streaming."""

    def __init__(self, settings: Settings):
        """Initialize Kafka client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.producer: Optional[KafkaProducer] = None
        self.consumers: dict[str, KafkaConsumer] = {}

    async def initialize(self) -> None:
        """Initialize Kafka producer."""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.settings.kafka_bootstrap_servers,
                value_serializer=lambda v: str(v).encode("utf-8") if isinstance(v, str) else v,
            )
            logger.info("Kafka producer initialized")
        except KafkaError as e:
            logger.error("Failed to initialize Kafka producer", error=str(e))
            raise

    async def close(self) -> None:
        """Close Kafka connections."""
        if self.producer:
            self.producer.close()
            logger.info("Kafka producer closed")

        for consumer_id, consumer in self.consumers.items():
            consumer.close()
            logger.info("Kafka consumer closed", consumer_id=consumer_id)

    async def publish(self, topic: str, message: Any, key: Optional[str] = None) -> None:
        """Publish message to Kafka topic.

        Args:
            topic: Kafka topic name
            message: Message to publish (will be JSON serialized)
            key: Optional message key for partitioning
        """
        if not self.producer:
            raise RuntimeError("Kafka producer not initialized")

        try:
            import json

            message_bytes = (
                json.dumps(message).encode("utf-8")
                if isinstance(message, (dict, list))
                else str(message).encode("utf-8")
            )
            key_bytes = key.encode("utf-8") if key else None

            self.producer.send(topic, value=message_bytes, key=key_bytes)
            self.producer.flush()

            logger.info("Message published to Kafka", topic=topic)
        except KafkaError as e:
            logger.error("Kafka publish failed", error=str(e))
            raise

    async def subscribe(
        self,
        topic: str,
        consumer_id: str,
        callback: Callable[[dict], None],
    ) -> None:
        """Subscribe to Kafka topic.

        Args:
            topic: Kafka topic to subscribe to
            consumer_id: Unique consumer ID
            callback: Function to call for each message
        """
        try:
            consumer = KafkaConsumer(
                topic,
                bootstrap_servers=self.settings.kafka_bootstrap_servers,
                group_id=self.settings.kafka_group_id,
                auto_offset_reset=self.settings.kafka_auto_offset_reset,
                value_deserializer=lambda m: m.decode("utf-8") if m else None,
            )

            self.consumers[consumer_id] = consumer

            # Non-blocking message handling (in production, use async consumer)
            for message in consumer:
                try:
                    import json

                    data = json.loads(message.value) if message.value else {}
                    callback(data)
                except json.JSONDecodeError:
                    logger.warning("Failed to parse Kafka message", topic=topic)

        except KafkaError as e:
            logger.error("Kafka subscribe failed", error=str(e))
            raise

    async def health_check(self) -> bool:
        """Check Kafka connectivity.

        Returns:
            True if Kafka is accessible, False otherwise
        """
        try:
            # Simple check: try to get metadata
            from kafka.admin import KafkaAdminClient

            admin = KafkaAdminClient(
                bootstrap_servers=self.settings.kafka_bootstrap_servers,
                request_timeout_ms=5000,
            )
            admin.close()
            return True
        except KafkaError as e:
            logger.error("Kafka health check failed", error=str(e))
            return False
