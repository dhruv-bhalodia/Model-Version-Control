import json
import time

from mlvc.config import settings


def connect_with_retry(retries: int = 10, delay: int = 5):
    from kafka import KafkaProducer
    from kafka.errors import NoBrokersAvailable

    for attempt in range(retries):
        try:
            return KafkaProducer(
                bootstrap_servers=settings.kafka_bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode(),
            )
        except NoBrokersAvailable:
            if attempt == retries - 1:
                raise
            time.sleep(delay)
