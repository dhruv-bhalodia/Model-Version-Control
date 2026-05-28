from __future__ import annotations

import time
from typing import Any


class ModelSidecar:
    """Wraps a model to log predictions to Kafka (or HTTP fallback)."""

    def __init__(self, model, version_id: str, project_id: str, kafka_config: dict):
        self.model = model
        self.version_id = version_id
        self.project_id = project_id
        self._producer = None
        self._kafka_config = kafka_config

    @property
    def producer(self):
        if self._producer is None:
            self._producer = self._connect()
        return self._producer

    def _connect(self):
        try:
            from kafka import KafkaProducer
            import json
            from kafka.errors import NoBrokersAvailable

            for attempt in range(5):
                try:
                    return KafkaProducer(
                        value_serializer=lambda v: json.dumps(v).encode(),
                        **self._kafka_config,
                    )
                except NoBrokersAvailable:
                    if attempt == 4:
                        return None
                    time.sleep(5)
        except ImportError:
            return None

    def predict(self, X) -> Any:
        start = time.monotonic()
        prediction = self.model.predict(X)
        latency_ms = (time.monotonic() - start) * 1000

        event = {
            "version_id": self.version_id,
            "project_id": self.project_id,
            "timestamp": time.time(),
            "inputs": self._serialize(X),
            "prediction": self._serialize(prediction),
            "latency_ms": latency_ms,
        }

        p = self.producer
        if p is not None:
            p.send("mlvc.predictions", value=event).add_errback(self._on_error)

        return prediction

    def _serialize(self, obj) -> Any:
        if hasattr(obj, "tolist"):
            return obj.tolist()
        if hasattr(obj, "to_dict"):
            return obj.to_dict(orient="records")
        return obj

    def _on_error(self, exc):
        pass  # Fire-and-forget: prediction must not fail due to monitoring

    # Delegate attribute access to the wrapped model
    def __getattr__(self, name):
        return getattr(self.model, name)
