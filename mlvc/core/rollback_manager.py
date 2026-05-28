from __future__ import annotations

import os

from mlvc.storage.metadata_store import MetadataStore, ModelVersion


class RollbackManager:
    def __init__(self, db: MetadataStore):
        self.db = db

    @classmethod
    def from_config(cls) -> "RollbackManager":
        return cls(db=MetadataStore.from_config())

    def rollback(
        self,
        project_name: str,
        target_version_identifier: str,
        reason: str,
        performed_by: str = "",
        current_version_identifier: str = "latest",
    ) -> dict:
        performed_by = performed_by or os.environ.get("USER", "unknown")
        project = self.db.get_project_by_name(project_name)

        current = self.db.get_version(project.id, current_version_identifier)
        target = self.db.get_version(project.id, target_version_identifier)

        self.db.record_rollback(
            project_id=project.id,
            from_version_id=current.id,
            to_version_id=target.id,
            reason=reason,
            performed_by=performed_by,
        )

        return {"from_version": current, "to_version": target, "reason": reason}
