import io
from typing import Any, Optional
from .base import ProtocolParser, ParseResult

try:
    from google.protobuf import message, descriptor_pb2, descriptor_pool, message_factory
    from google.protobuf.internal import decoder
    PROTOBUF_AVAILABLE = True
except ImportError:
    PROTOBUF_AVAILABLE = False


class ProtobufParser(ProtocolParser):
    MAX_RECURSION_DEPTH = 32
    MAX_PARSE_BYTES = 10 * 1024 * 1024

    def __init__(self, schema_path: Optional[str] = None):
        super().__init__(schema_path)
        self.message_factory = None
        self.message_class = None
        self._recursion_depth = 0
        if schema_path and PROTOBUF_AVAILABLE:
            self._load_schema(schema_path)

    def _load_schema(self, schema_path: str):
        try:
            pool = descriptor_pool.DescriptorPool()
            with open(schema_path, "rb") as f:
                file_desc = descriptor_pb2.FileDescriptorProto.FromString(f.read())
            pool.Add(file_desc)
            self.message_factory = message_factory.MessageFactory(pool)
            message_types = file_desc.message_type
            if message_types:
                self.message_class = self.message_factory.GetPrototype(
                    pool.FindMessageTypeByName(f"{file_desc.package}.{message_types[0].name}" if file_desc.package else message_types[0].name)
                )
        except Exception:
            pass

    def parse(self, data: bytes) -> ParseResult:
        if not PROTOBUF_AVAILABLE:
            return ParseResult(success=False, error="protobuf library not installed", error_type="ImportError")

        if len(data) > self.MAX_PARSE_BYTES:
            return ParseResult(success=False, error=f"Data too large ({len(data)} bytes)", error_type="DataTooLarge")

        try:
            self._recursion_depth = 0
            if self.message_class:
                msg = self.message_class()
                msg.ParseFromString(data)
                return ParseResult(success=True, data=msg)
            else:
                self._raw_parse(data)
                return ParseResult(success=True, data={"raw": "parsed"})
        except RecursionError as e:
            return ParseResult(success=False, error=str(e), error_type="RecursionError")
        except Exception as e:
            return ParseResult(success=False, error=str(e), error_type=type(e).__name__)

    def _raw_parse(self, data: bytes):
        pos = 0
        while pos < len(data):
            try:
                (tag, pos) = decoder._DecodeVarint(data, pos)
                wire_type = tag & 0x7
                field_number = tag >> 3

                if wire_type == 0:
                    (_, pos) = decoder._DecodeVarint(data, pos)
                elif wire_type == 1:
                    pos += 8
                elif wire_type == 2:
                    (length, pos) = decoder._DecodeVarint(data, pos)
                    length = min(length, self.MAX_PARSE_BYTES)
                    pos += length
                elif wire_type == 3:
                    pass
                elif wire_type == 4:
                    pass
                elif wire_type == 5:
                    pos += 4
                else:
                    raise ValueError(f"Unknown wire type: {wire_type}")
            except Exception:
                break

    def serialize(self, message: Any) -> bytes:
        if hasattr(message, "SerializeToString"):
            return message.SerializeToString()
        return b""
