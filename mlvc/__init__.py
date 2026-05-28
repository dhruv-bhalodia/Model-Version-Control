from mlvc.monitoring.sidecar import ModelSidecar


def wrap(model, version: str, project: str, **kwargs) -> ModelSidecar:
    """Wrap a model with the monitoring sidecar for production use."""
    from mlvc.config import settings
    kafka_config = {
        "bootstrap_servers": settings.kafka_bootstrap_servers,
    }
    return ModelSidecar(
        model=model,
        version_id=version,
        project_id=project,
        kafka_config=kafka_config,
        **kwargs,
    )
