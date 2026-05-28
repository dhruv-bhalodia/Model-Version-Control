"""LLM query layer over version metadata (Phase 4)."""
from __future__ import annotations

import hashlib

from mlvc.config import settings
from mlvc.storage.metadata_store import MetadataStore


class QueryEngine:
    def __init__(self, db: MetadataStore, api_key: str, model: str, cache=None):
        self.db = db
        self.api_key = api_key
        self.model = model
        self._llm = None
        self._cache = cache  # mlvc.storage.cache.Cache instance or None

    @classmethod
    def from_config(cls) -> "QueryEngine":
        cache = None
        try:
            from mlvc.storage.cache import Cache
            cache = Cache.from_config()
        except Exception:
            pass
        return cls(
            db=MetadataStore.from_config(),
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            cache=cache,
        )

    @property
    def llm(self):
        if self._llm is None:
            from google import genai
            self._llm = genai.Client(api_key=self.api_key)
        return self._llm

    def query(self, question: str, project_name: str) -> str:
        cache_key = self._cache_key(question, project_name)

        if self._cache is not None:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached["answer"]

        project = self.db.get_project_by_name(project_name)
        versions = self.db.list_versions(project.id, limit=50)
        rollbacks = self.db.list_rollbacks(project.id)

        context = self._build_context(versions, rollbacks)
        prompt = (
            f'You are a version history expert for the ML project "{project_name}".\n'
            f"Answer the user\'s question concisely and directly.\n"
            f"Use only the provided data. If the answer is not in the data, say so. Do NOT guess.\n\n"
            f"Data:\n{context}\n\n"
            f"Question: {question}"
        )
        from google.genai import types
        response = self.llm.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0),
        )
        answer = response.text

        if self._cache is not None:
            self._cache.set(cache_key, {"answer": answer}, ttl=300)  # 5-minute TTL

        return answer

    def _build_context(self, versions, rollbacks) -> str:
        lines = ["=== Version History ==="]
        for v in versions:
            line = (
                f"v{v.version_number} ({v.artifact_hash[:8]}) by {v.author} "
                f"on {v.created_at.date()}: {v.commit_message}"
            )
            if v.metrics:
                metrics_str = ", ".join(f"{k}={val:.4f}" for k, val in v.metrics.items())
                line += f" | metrics: {metrics_str}"
            if v.dataset_name:
                line += f" | dataset: {v.dataset_name}"
            lines.append(line)

        if rollbacks:
            lines.append("\n=== Rollbacks ===")
            for r in rollbacks:
                lines.append(
                    f"v{r['from_version']} → v{r['to_version']} on {r['performed_at'].date()} "
                    f"by {r['performed_by']}: {r['reason']}"
                )
        return "\n".join(lines)

    @staticmethod
    def _cache_key(question: str, project_name: str) -> str:
        raw = f"{project_name}::{question.strip().lower()}"
        return "mlvc:query:" + hashlib.sha256(raw.encode()).hexdigest()[:16]
