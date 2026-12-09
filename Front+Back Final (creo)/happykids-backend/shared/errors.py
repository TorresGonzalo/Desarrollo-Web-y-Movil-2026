
from typing import Any, Optional


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        error_body: dict[str, Any] = {
            "code": self.code,
            "message": self.message
        }

        if self.details is not None:
            error_body["details"] = self.details

        return {"error": error_body}
