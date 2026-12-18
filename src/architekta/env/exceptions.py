"""Exception hierarchy for environment management."""


class EnvError(Exception):
    """Base of the errors that stop a command of environment management."""


class InvalidPackagePath(EnvError):
    """Raised when no package is named, or when a package or its folder does not exist."""


class CondaEnvNotFound(EnvError):
    """Raised when the target Conda environment is not the active one, or is the base one."""
