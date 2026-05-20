import io
import json
from typing import Any, Optional
from .base import ProtocolParser, ParseResult

try:
    import fastavro
    AVRO_AVAILABLE = True
except ImportError:
    AVRO_AVAILABLE = False


class AvroParser(ProtocolParser):
    MAX_PARSE_BYTES = 10 * 1024 * 1024

    DEFAULT_SCHEMA = {
        "type": "record",
        "name": "TestRecord",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "name", "type": "string"},
            {"name": "value", "type": ["null", "double"], "default": None},
        ],
    }

    def __init__(self, schema_path: Optional[str] = None):
        super().__init__(schema_path)
        self.schema = self.DEFAULT_SCHEMA
        if schema_path:
            self._load_schema(schema_path)

    def _load_schema(self, schema_path: str):
        try:
            with open(schema_path, "r") as f:
                self.schema = json.load(f)
        except Exception:
            self.schema = self.DEFAULT_SCHEMA

    def parse(self, data: bytes) -> ParseResult:
        if not AVRO_AVAILABLE:
            return ParseResult(success=False, error="fastavro library not installed", error_type="ImportError")

        if len(data) > self.MAX_PARSE_BYTES:
            return ParseResult(success=False, error=f"Data too large ({len(data)} bytes)", error_type="DataTooLarge")

        try:
            bio = io.BytesIO(data)
            result = list(fastavro.schemaless_reader(bio, self.schema))
            return ParseResult(success=True, data=result)
        except RecursionError as e:
            return ParseResult(success=False, error=str(e), error_type="RecursionError")
        except Exception as e:
            return ParseResult(success=False, error=str(e), error_type=type(e).__name__))

    def serialize(self, message: Any) -> bytes:
        if not AVRO_AVAILABLE:
            return b""
        try:
            bio = io.BytesIO()
            fastavro.schemaless_writer(bio, self.schema, message)
            return bio.getvalue()
        except Exception:
            return b""
