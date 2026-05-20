import os
import tempfile
import shutil
import subprocess
from .base import LanguageExecutor, ExecutorResult


class GoExecutor(LanguageExecutor):
    GO_SOURCE = r'''
package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"os"
)

func decodeVarint(buf []byte) (uint64, int, error) {
	var x uint64
	var s uint
	for i, b := range buf {
		if i >= 10 {
			return 0, 0, fmt.Errorf("varint too long")
		}
		if b < 0x80 {
			return x | uint64(b)<<s, i + 1, nil
		}
		x |= uint64(b&0x7f) << s
		s += 7
	}
	return 0, 0, io.ErrUnexpectedEOF
}

func parseProtobuf(data []byte) error {
	pos := 0
	for pos < len(data) {
		tag, n, err := decodeVarint(data[pos:])
		if err != nil {
			return nil
		}
		pos += n
		wireType := tag & 0x7
		switch wireType {
		case 0:
			_, n, err := decodeVarint(data[pos:])
			if err != nil {
				return nil
			}
			pos += n
		case 1:
			pos += 8
		case 2:
			length, n, err := decodeVarint(data[pos:])
			if err != nil {
				return nil
			}
			pos += n + int(length)
		case 5:
			pos += 4
		default:
			return nil
		}
	}
	return nil
}

func parseThrift(data []byte) error {
	buf := bytes.NewBuffer(data)
	buf.ReadByte()
	buf.ReadByte()
	for {
		ftype, err := buf.ReadByte()
		if err != nil || ftype == 0 {
			return nil
		}
		buf.ReadByte()
		buf.ReadByte()
		switch ftype {
		case 2:
			buf.ReadByte()
		case 3:
			buf.ReadByte()
		case 4:
			buf.ReadByte()
			buf.ReadByte()
		case 5:
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
		case 6:
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
		case 7:
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
			buf.ReadByte()
		case 8:
			var length int32
			binary.Read(buf, binary.BigEndian, &length)
			buf.Next(int(length))
		default:
			return nil
		}
	}
}

func parseAvro(data []byte) error {
	buf := bytes.NewBuffer(data)
	var id int32
	binary.Read(buf, binary.LittleEndian, &id)
	var nameLen int32
	binary.Read(buf, binary.LittleEndian, &nameLen)
	if nameLen > 0 && nameLen < 1000 {
		buf.Next(int(nameLen))
	}
	return nil
}

func main() {
	protocol := os.Args[1]
	data, err := io.ReadAll(os.Stdin)
	if err != nil {
		fmt.Fprintf(os.Stderr, "Read error: %v\n", err)
		os.Exit(1)
	}

	var parseErr error
	switch protocol {
	case "protobuf":
		parseErr = parseProtobuf(data)
	case "thrift":
		parseErr = parseThrift(data)
	case "avro":
		parseErr = parseAvro(data)
	default:
		fmt.Fprintf(os.Stderr, "Unknown protocol: %s\n", protocol)
		os.Exit(1)
	}

	if parseErr != nil {
		fmt.Fprintf(os.Stderr, "Parse error: %v\n", parseErr)
		os.Exit(1)
	}

	fmt.Println("OK")
	os.Exit(0)
}
'''

    def __init__(self, timeout: float = 5.0):
        super().__init__(timeout)
        self._binary_path = self._compile_binary()

    def _compile_binary(self) -> str:
        tmpdir = tempfile.mkdtemp(prefix="protofuzz_go_")
        src_path = os.path.join(tmpdir, "main.go")

        with open(src_path, "w") as f:
            f.write(self.GO_SOURCE)

        binary_path = os.path.join(tmpdir, "protofuzz_go_parser")

        try:
            result = subprocess.run(
                ["go", "build", "-o", binary_path, src_path],
                capture_output=True,
                timeout=30,
            )
            if result.returncode != 0:
                self._cleanup(tmpdir)
                return None
            return binary_path
        except Exception:
            self._cleanup(tmpdir)
            return None

    def _cleanup(self, tmpdir: str):
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass

    def execute(self, protocol: str, data: bytes) -> ExecutorResult:
        if not self._binary_path or not os.path.exists(self._binary_path):
            return ExecutorResult(
                success=False,
                language=self.language,
                protocol=protocol,
                return_code=-1,
                stdout="",
                stderr="Go binary not available (compilation failed or go not installed)",
                error_type="BinaryNotFound",
                crash_stack="Go binary not available",
                execution_time=0.0,
            )

        command = [self._binary_path, protocol]
        return self._run_subprocess(command, input_data=data, protocol=protocol)

    def __del__(self):
        try:
            if hasattr(self, "_binary_path") and self._binary_path:
                tmpdir = os.path.dirname(self._binary_path)
                self._cleanup(tmpdir)
        except Exception:
            pass
