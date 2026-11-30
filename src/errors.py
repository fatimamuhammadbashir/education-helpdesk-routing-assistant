"""Typed application errors."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for errors that should be shown cleanly to a CLI user."""

    code = "app_error"

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.field = field
        self.details = details

    def to_dict(self) -> dict:
        payload: dict[str, Any] = {
            "error": {"type": self.code, "message": self.message}
        }
        if self.field:
            payload["error"]["field"] = self.field
        if self.details is not None:
            payload["error"]["details"] = self.details
        return payload


class ValidationError(AppError):
    code = "validation_error"


class ParseError(AppError):
    code = "parse_error"


class ClassificationError(AppError):
    code = "classification_error"


class StorageError(AppError):
    code = "storage_error"


class ReviewError(AppError):
    code = "review_error"


class OverrideError(AppError):
    code = "override_error"
