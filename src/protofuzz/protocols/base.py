from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class ParseResult:
    def __init__(self, success: bool, data: Any = None, error: str = None, error_type: str = None):
        self.success = success
        self.data = data
        self.error = error
        self.error_type = error_type

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "data": str(self.data) if self.data is not None else None,
            "error": self.error,
            "error_type": self.error_type,
        }


class ProtocolParser(ABC):
    def __init__(self, schema_path: Optional[str] = None):
        self.schema_path = schema_path
        self.name = self.__class__.__name__.replace("Parser", "").lower()

    @abstractmethod
    def parse(self, data: bytes) -> ParseResult:
        pass

    @abstractmethod
    def serialize(self, message: Any) -> bytes:
        pass

    def get_name(self) -> str:
        return self.name
