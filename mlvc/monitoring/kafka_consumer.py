"""Base Kafka consumer with graceful retry and backoff."""
from __future__ import annotations

import json
import logging
import time
from typing import Callable

log = logging.getLogger(__name__)


class KafkaConsumerBase:
    def __init__(
        self,
        topics: list[str],
        bootstrap_servers: str,
        group_id: str = "mlvc-consumer",
        max_poll_records: int = 500,
    ):
        self.topics = topics
        self.bootstrap_servers = bootstrap_servers
        self.group_id = group_id
        self.max_poll_records = max_poll_records
        self._consumer = None

    def _connect(self, retries: int = 10, delay: int = 5):
        from kafka import KafkaConsumer
        from kafka.errors import NoBrokersAvailable

        for attempt in range(retries):
            try:
                consumer = KafkaConsumer(
                    *self.topics,
                    bootstrap_servers=self.bootstrap_servers,
                    group_id=self.group_id,
                    value_deserializer=lambda v: json.loads(v.decode()),
                    max_poll_records=self.max_poll_records,
                    auto_offset_reset="latest",
                    fetch_max_bytes=52_428_800,  # 50MB
                )
                log.info(f"Connected to Kafka, consuming {self.topics}")
                return consumer
            except NoBrokersAvailable:
                if attempt == retries - 1:
                    raise
                log.warning(f"Kafka not ready (attempt {attempt + 1}/{retries}), retrying in {delay}s")
                time.sleep(delay)

    def run(self, handler: Callable[[dict], None]) -> None:
        """Consume messages forever, calling handler(event) for each."""
        if self._consumer is None:
            self._consumer = self._connect()

        for message in self._consumer:
            try:
                handler(message.value)
            except Exception as e:
                log.error(f"Handler error on message from {message.topic}: {e}")

    def close(self) -> None:
        if self._consumer:
            self._consumer.close()
            self._consumer = None
