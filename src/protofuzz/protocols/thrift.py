import io
from typing import Any, Optional
from .base import ProtocolParser, ParseResult

try:
    from thrift.transport import TTransport
    from thrift.protocol import TBinaryProtocol, TCompactProtocol
    THRIFT_AVAILABLE = True
except ImportError:
    THRIFT_AVAILABLE = False


class ThriftParser(ProtocolParser):
    MAX_RECURSION_DEPTH = 32

    def __init__(self, schema_path: Optional[str] = None):
        super().__init__(schema_path)
        self._recursion_depth = 0

    def parse(self, data: bytes) -> ParseResult:
        if not THRIFT_AVAILABLE:
            return ParseResult(success=False, error="thrift library not installed", error_type="ImportError")

        try:
            self._recursion_depth = 0
            transport = TTransport.TMemoryBuffer(data)
            protocol = TBinaryProtocol.TBinaryProtocol(transport)
            result = self._parse_structure(protocol)
            return ParseResult(success=True, data=result)
        except RecursionError as e:
            return ParseResult(success=False, error=str(e), error_type="RecursionError")
        except Exception as e:
            return ParseResult(success=False, error=str(e), error_type=type(e).__name__)

    def _parse_structure(self, protocol) -> dict:
        self._recursion_depth += 1
        if self._recursion_depth > self.MAX_RECURSION_DEPTH:
            self._recursion_depth -= 1
            raise RecursionError(f"Max recursion depth exceeded ({self.MAX_RECURSION_DEPTH})
        try:
            result = {}
            protocol.readStructBegin()
            while True:
                (fname, ftype, fid) = protocol.readFieldBegin()
                if ftype == 0:
                    break
                value = self._read_value(protocol, ftype)
                result[fid] = value
                protocol.readFieldEnd()
            protocol.readStructEnd()
            return result
        finally:
            self._recursion_depth -= 1

    def _read_value(self, protocol, ftype: int) -> Any:
        if ftype == 2:
            return protocol.readBool()
        elif ftype == 3:
            return protocol.readByte()
        elif ftype == 4:
            return protocol.readI16()
        elif ftype == 5:
            return protocol.readI32()
        elif ftype == 6:
            return protocol.readI64()
        elif ftype == 7:
            return protocol.readDouble()
        elif ftype == 8:
            return protocol.readString()
        elif ftype == 9:
            return self._parse_structure(protocol)
        elif ftype == 10:
            result = []
            (etype, size) = protocol.readListBegin()
            size = min(size, 1000)
            for _ in range(size):
                result.append(self._read_value(protocol, etype))
            protocol.readListEnd()
            return result
        elif ftype == 11:
            result = {}
            (ktype, vtype, size) = protocol.readMapBegin()
            size = min(size, 1000)
            for _ in range(size):
                key = self._read_value(protocol, ktype)
                value = self._read_value(protocol, vtype)
                result[key] = value
            protocol.readMapEnd()
            return result
        elif ftype == 12:
            result = []
            (etype, size) = protocol.readSetBegin()
            size = min(size, 1000)
            for _ in range(size):
                result.append(self._read_value(protocol, etype))
            protocol.readSetEnd()
            return result
        else:
            protocol.skip(ftype)
            return None

    def serialize(self, message: Any) -> bytes:
        if not THRIFT_AVAILABLE:
            return b""
        try:
            transport = TTransport.TMemoryBuffer()
            protocol = TBinaryProtocol.TBinaryProtocol(transport)
            self._write_value(protocol, 12, message)
            return transport.getvalue()
        except Exception:
            return b""

    def _write_value(self, protocol, ftype: int, value: Any):
        if ftype == 2:
            protocol.writeBool(value)
        elif ftype == 3:
            protocol.writeByte(value)
        elif ftype == 4:
            protocol.writeI16(value)
        elif ftype == 5:
            protocol.writeI32(value)
        elif ftype == 6:
            protocol.writeI64(value)
        elif ftype == 7:
            protocol.writeDouble(value)
        elif ftype == 8:
            protocol.writeString(value)
