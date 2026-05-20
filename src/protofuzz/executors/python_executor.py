import os
import tempfile
from .base import LanguageExecutor, ExecutorResult


class PythonExecutor(LanguageExecutor):
    PARSER_SCRIPT = r'''
import sys
import base64
import traceback
import resource

sys.setrecursionlimit(200)

try:
    resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, 32 * 1024 * 1024))
except Exception:
    pass

MAX_DATA_SIZE = 10 * 1024 * 1024

data = base64.b64decode(sys.stdin.read().strip())
protocol = sys.argv[1]

if len(data) > MAX_DATA_SIZE:
    print(f"ERROR: Data too large ({len(data)} bytes)", file=sys.stderr)
    sys.exit(1)

def parse_protobuf_safe(data):
    from google.protobuf.internal import decoder
    pos = 0
    depth = 0
    max_depth = 32
    while pos < len(data):
        try:
            (tag, new_pos) = decoder._DecodeVarint(data, pos)
            pos = new_pos
            wire_type = tag & 0x7
            if wire_type == 0:
                (_, pos) = decoder._DecodeVarint(data, pos)
            elif wire_type == 1:
                pos += 8
            elif wire_type == 2:
                (length, pos) = decoder._DecodeVarint(data, pos)
                length = min(length, MAX_DATA_SIZE)
                pos += length
            elif wire_type == 3:
                depth += 1
                if depth > max_depth:
                    raise RecursionError("Max nesting depth exceeded")
            elif wire_type == 4:
                depth -= 1
            elif wire_type == 5:
                pos += 4
            else:
                break
        except Exception:
            break

try:
    if protocol == "protobuf":
        parse_protobuf_safe(data)
    elif protocol == "thrift":
        from thrift.transport import TTransport
        from thrift.protocol import TBinaryProtocol
        transport = TTransport.TMemoryBuffer(data)
        proto = TBinaryProtocol.TBinaryProtocol(transport)
        depth = 0
        max_depth = 32
        def skip_safe(proto, ftype, depth):
            if depth > max_depth:
                raise RecursionError("Max nesting depth exceeded")
            if ftype == 9:
                proto.readStructBegin()
                while True:
                    (fname, ftype2, fid) = proto.readFieldBegin()
                    if ftype2 == 0:
                        break
                    skip_safe(proto, ftype2, depth + 1)
                    proto.readFieldEnd()
                proto.readStructEnd()
            elif ftype in (10, 12):
                (etype, size) = proto.readListBegin()
                size = min(size, 1000)
                for _ in range(size):
                    skip_safe(proto, etype, depth + 1)
                proto.readListEnd()
            elif ftype == 11:
                (ktype, vtype, size) = proto.readMapBegin()
                size = min(size, 1000)
                for _ in range(size):
                    skip_safe(proto, ktype, depth + 1)
                    skip_safe(proto, vtype, depth + 1)
                proto.readMapEnd()
            else:
                proto.skip(ftype)
        proto.readStructBegin()
        while True:
            (fname, ftype, fid) = proto.readFieldBegin()
            if ftype == 0:
                break
            skip_safe(proto, ftype, 0)
            proto.readFieldEnd()
        proto.readStructEnd()
    elif protocol == "avro":
        import fastavro
        import io
        schema = {
            "type": "record",
            "name": "TestRecord",
            "fields": [
                {"name": "id", "type": "int"},
                {"name": "name", "type": "string"},
            ],
        }
        bio = io.BytesIO(data)
        reader = fastavro.schemaless_reader(bio, schema)
        count = 0
        for _ in reader:
            count += 1
            if count > 1000:
                break
    print("OK")
    sys.exit(0)
except RecursionError as e:
    print(f"ERROR: RecursionError: {e}", file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)
except MemoryError as e:
    print(f"ERROR: MemoryError: {e}", file=sys.stderr)
    sys.exit(1)
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)
'''

    def __init__(self, timeout: float = 5.0):
        super().__init__(timeout)
        self._script_path = self._create_script()

    def _create_script(self) -> str:
        fd, path = tempfile.mkstemp(suffix=".py", prefix="protofuzz_py_")
        with os.fdopen(fd, "w") as f:
            f.write(self.PARSER_SCRIPT)
        return path

    def execute(self, protocol: str, data: bytes) -> ExecutorResult:
        import base64

        encoded = base64.b64encode(data).decode("ascii")
        command = ["python", self._script_path, protocol]
        return self._run_subprocess(command, input_data=encoded.encode("ascii"), protocol=protocol)

    def __del__(self):
        try:
            if hasattr(self, "_script_path") and os.path.exists(self._script_path):
                os.unlink(self._script_path)
        except Exception:
            pass
