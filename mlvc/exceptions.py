class MLVCError(Exception):
    pass

class ArtifactError(MLVCError):
    pass

class DatabaseError(MLVCError):
    pass

class VersionNotFoundError(MLVCError):
    pass

class ProjectNotFoundError(MLVCError):
    pass

class IntegrityError(MLVCError):
    pass

class ConfigurationError(MLVCError):
    pass

class DriftError(MLVCError):
    pass
