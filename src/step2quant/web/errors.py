"""Domain errors mapped to HTTP status codes in api.py."""


class NotFoundError(Exception):
    """Requested entity does not exist (-> HTTP 404)."""


class ConflictError(Exception):
    """Uniqueness / integrity conflict (-> HTTP 409)."""
