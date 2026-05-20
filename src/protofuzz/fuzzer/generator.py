import random
import struct
from typing import List


class DataGenerator:
    def __init__(self, seed: int = None):
        if seed is not None:
            random.seed(seed)
        self.seed = seed

    def generate_random_bytes(self, min_length: int = 0, max_length: int = 1024) -> bytes:
        length = random.randint(min_length, max_length)
        return bytes([random.randint(0, 255) for _ in range(length)])

    def generate_interesting_bytes(self) -> List[bytes]:
        interesting = []
        interesting.append(b"")
        interesting.append(b"\x00")
        interesting.append(b"\x00" * 16)
        interesting.append(b"\x00" * 256)
        interesting.append(b"\x00" * 1024)
        interesting.append(b"\xff")
        interesting.append(b"\xff" * 16)
        interesting.append(b"\xff" * 256)
        interesting.append(b"\x01\x02\x03\x04" * 64)
        interesting.append(b"\x7f" * 128)
        interesting.append(b"\x80" * 128)
        interesting.append(b"A" * 1024)
        interesting.append(struct.pack("<I", 0xFFFFFFFF))
        interesting.append(struct.pack("<I", 0x00000000))
        interesting.append(struct.pack("<Q", 0xFFFFFFFFFFFFFFFF))
        interesting.append(struct.pack("<d", float("inf")))
        interesting.append(struct.pack("<d", float("nan")))
        interesting.append(struct.pack("<d", float("-inf")))
        for i in range(1, 32):
            interesting.append(b"\x00" * i)
            interesting.append(b"\xff" * i)
        return interesting

    def generate_malformed_protobuf(self) -> List[bytes]:
        malformed = []
        malformed.append(b"\x08\x96\x01")
        malformed.append(b"\x08\xff\xff\xff\xff\xff\xff\xff\xff\xff\x01")
        malformed.append(b"\x0a\x03foo\x10\x01")
        malformed.append(b"\x0a\x80\x80\x80\x80\x01")
        malformed.append(b"\x08\x01\x10\x02\x18\x03\x20\x04\x28\x05\x30\x06\x38\x07")
        malformed.append(b"\x0d\x00\x00\xc0\x7f")
        malformed.append(b"\x09\x00\x00\x00\x00\x00\x00\xf0\x7f")
        malformed.append(b"\x08")
        malformed.append(b"\x08\x01\x0a")
        malformed.append(b"\x0a\xff\xff\xff\xff\x7f")
        return malformed

    def generate_malformed_thrift(self) -> List[bytes]:
        malformed = []
        malformed.append(b"\x80\x01\x00\x01\x00\x00\x00\x04test\x00\x00")
        malformed.append(b"\x80\x01\x00\x01\x00\x00\x00\x04test")
        malformed.append(b"\x0b\x00\x01\x00\x00\x00\x03foo\x00")
        malformed.append(b"\x08\x00\x01\xff\xff\xff\xff")
        malformed.append(b"\x0a\x00\x01\x00\x00\x00\x01\x08\x00\x01\x01")
        malformed.append(b"\x0f\x00\x01")
        malformed.append(b"\x0c\x00\x01\x00\x00\x00\x00")
        malformed.append(b"\x0d\x00\x01\x41\x41\x41\x41\x41\x41\x41\x41")
        return malformed

    def generate_malformed_avro(self) -> List[bytes]:
        malformed = []
        malformed.append(b"\x04\x06foo\x06bar\x00")
        malformed.append(b"\xff\xff\xff\xff\xff\xff\xff\xff")
        malformed.append(b"\x00")
        malformed.append(b"\x02\x00")
        malformed.append(b"\x06foo\x00")
        malformed.append(b"\x04\x00\x00\x00\x00")
        malformed.append(b"\x80\x80\x80\x80\x80\x80\x80\x80\x80\x01")
        return malformed

    def generate_all_malformed(self, protocol: str = None) -> List[bytes]:
        all_data = self.generate_interesting_bytes()
        if protocol is None or protocol.lower() == "protobuf":
            all_data.extend(self.generate_malformed_protobuf())
        if protocol is None or protocol.lower() == "thrift":
            all_data.extend(self.generate_malformed_thrift())
        if protocol is None or protocol.lower() == "avro":
            all_data.extend(self.generate_malformed_avro())
        return all_data

    def generate_fuzzed_data(self, count: int = 100, protocol: str = None) -> List[bytes]:
        data = self.generate_all_malformed(protocol)
        for _ in range(max(0, count - len(data))):
            data.append(self.generate_random_bytes(0, 2048))
        random.shuffle(data)
        return data[:count]
