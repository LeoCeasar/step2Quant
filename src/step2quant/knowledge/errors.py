"""Domain errors mapped to HTTP status codes in api.py."""


class NotFoundError(Exception):
    """Requested entity does not exist (-> HTTP 404)."""


class ConflictError(Exception):
    """Uniqueness / integrity conflict (-> HTTP 409)."""


class ValidationError(Exception):
    """Bad input that is neither a missing row nor a uniqueness conflict (-> HTTP 400)."""
