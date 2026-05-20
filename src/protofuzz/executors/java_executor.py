import os
import tempfile
import shutil
import subprocess
from .base import LanguageExecutor, ExecutorResult


class JavaExecutor(LanguageExecutor):
    JAVA_SOURCE = r'''
import java.io.*;
import java.nio.*;

public class Parser {

    public static int decodeVarint(ByteBuffer buf) {
        int x = 0;
        int s = 0;
        for (int i = 0; i < 10; i++) {
            if (!buf.hasRemaining()) return -1;
            int b = buf.get() & 0xFF;
            if (b < 0x80) {
                return x | (b << s);
            }
            x |= (b & 0x7F) << s;
            s += 7;
        }
        return -1;
    }

    public static void parseProtobuf(byte[] data) {
        ByteBuffer buf = ByteBuffer.wrap(data);
        while (buf.hasRemaining()) {
            int tag = decodeVarint(buf);
            if (tag < 0) break;
            int wireType = tag & 0x7;
            switch (wireType) {
                case 0:
                    decodeVarint(buf);
                    break;
                case 1:
                    if (buf.remaining() >= 8) buf.position(buf.position() + 8);
                    break;
                case 2:
                    int length = decodeVarint(buf);
                    if (length > 0 && buf.remaining() >= length) {
                        buf.position(buf.position() + length);
                    }
                    break;
                case 5:
                    if (buf.remaining() >= 4) buf.position(buf.position() + 4);
                    break;
                default:
                    return;
            }
        }
    }

    public static void parseThrift(byte[] data) {
        ByteBuffer buf = ByteBuffer.wrap(data);
        if (buf.remaining() < 2) return;
        buf.get();
        buf.get();
        while (buf.hasRemaining()) {
            byte ftype = buf.get();
            if (ftype == 0) break;
            if (buf.remaining() < 2) break;
            buf.getShort();
            switch (ftype) {
                case 2:
                    if (buf.hasRemaining()) buf.get();
                    break;
                case 3:
                    if (buf.hasRemaining()) buf.get();
                    break;
                case 4:
                    if (buf.remaining() >= 2) buf.getShort();
                    break;
                case 5:
                    if (buf.remaining() >= 4) buf.getInt();
                    break;
                case 6:
                    if (buf.remaining() >= 8) buf.getLong();
                    break;
                case 7:
                    if (buf.remaining() >= 8) buf.getDouble();
                    break;
                case 8:
                    if (buf.remaining() >= 4) {
                        int len = buf.getInt();
                        if (len > 0 && buf.remaining() >= len) {
                            buf.position(buf.position() + len);
                        }
                    }
                    break;
                default:
                    return;
            }
        }
    }

    public static void parseAvro(byte[] data) {
        ByteBuffer buf = ByteBuffer.wrap(data);
        if (buf.remaining() >= 4) {
            buf.getInt();
        }
    }

    public static void main(String[] args) {
        if (args.length < 1) {
            System.err.println("Usage: java Parser <protocol>");
            System.exit(1);
        }
        String protocol = args[0];

        try {
            ByteArrayOutputStream baos = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            int n;
            while ((n = System.in.read(buffer)) != -1) {
                baos.write(buffer, 0, n);
            }
            byte[] data = baos.toByteArray();

            switch (protocol) {
                case "protobuf":
                    parseProtobuf(data);
                    break;
                case "thrift":
                    parseThrift(data);
                    break;
                case "avro":
                    parseAvro(data);
                    break;
                default:
                    System.err.println("Unknown protocol: " + protocol);
                    System.exit(1);
            }

            System.out.println("OK");
            System.exit(0);
        } catch (Exception e) {
            System.err.println("Error: " + e.getMessage());
            e.printStackTrace(System.err);
            System.exit(1);
        }
    }
}
'''

    def __init__(self, timeout: float = 5.0):
        super().__init__(timeout)
        self._class_path = self._compile_class()

    def _compile_class(self) -> str:
        tmpdir = tempfile.mkdtemp(prefix="protofuzz_java_")
        src_path = os.path.join(tmpdir, "Parser.java")

        with open(src_path, "w") as f:
            f.write(self.JAVA_SOURCE)

        try:
            result = subprocess.run(
                ["javac", src_path],
                capture_output=True,
                timeout=30,
            )
            if result.returncode != 0:
                self._cleanup(tmpdir)
                return None
            return tmpdir
        except Exception:
            self._cleanup(tmpdir)
            return None

    def _cleanup(self, tmpdir: str):
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass

    def execute(self, protocol: str, data: bytes) -> ExecutorResult:
        if not self._class_path or not os.path.exists(self._class_path):
            return ExecutorResult(
                success=False,
                language=self.language,
                protocol=protocol,
                return_code=-1,
                stdout="",
                stderr="Java class not available (compilation failed or javac not installed)",
                error_type="ClassNotFound",
                crash_stack="Java class not available",
                execution_time=0.0,
            )

        command = ["java", "-cp", self._class_path, "Parser", protocol]
        return self._run_subprocess(command, input_data=data, protocol=protocol)

    def __del__(self):
        try:
            if hasattr(self, "_class_path") and self._class_path:
                self._cleanup(self._class_path)
        except Exception:
            pass
