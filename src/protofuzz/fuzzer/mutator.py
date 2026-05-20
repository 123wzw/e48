import random
import struct
from typing import List


class Mutator:
    def __init__(self, seed: int = None):
        if seed is not None:
            random.seed(seed)
        self.mutation_types = [
            self.bit_flip,
            self.byte_flip,
            self.insert_bytes,
            self.delete_bytes,
            self.duplicate_bytes,
            self.overwrite_bytes,
            self.arithmetic_inc,
            self.arithmetic_dec,
            self.replace_with_interesting,
        ]

    def mutate(self, data: bytes, mutation_count: int = 1) -> bytes:
        result = data
        for _ in range(mutation_count):
            mutation = random.choice(self.mutation_types)
            try:
                result = mutation(result)
            except Exception:
                pass
        return result

    def bit_flip(self, data: bytes) -> bytes:
        if not data:
            return data
        data_list = list(data)
        byte_idx = random.randint(0, len(data_list) - 1)
        bit_idx = random.randint(0, 7)
        data_list[byte_idx] ^= (1 << bit_idx)
        return bytes(data_list)

    def byte_flip(self, data: bytes) -> bytes:
        if not data:
            return data
        data_list = list(data)
        num_flips = min(random.randint(1, 4), len(data_list))
        for _ in range(num_flips):
            idx = random.randint(0, len(data_list) - 1)
            data_list[idx] ^= 0xFF
        return bytes(data_list)

    def insert_bytes(self, data: bytes) -> bytes:
        data_list = list(data)
        insert_pos = random.randint(0, len(data_list))
        num_bytes = random.randint(1, 32)
        new_bytes = [random.randint(0, 255) for _ in range(num_bytes)]
        data_list[insert_pos:insert_pos] = new_bytes
        return bytes(data_list)

    def delete_bytes(self, data: bytes) -> bytes:
        if len(data) < 2:
            return data
        data_list = list(data)
        delete_pos = random.randint(0, len(data_list) - 2)
        delete_len = random.randint(1, min(16, len(data_list) - delete_pos - 1))
        del data_list[delete_pos:delete_pos + delete_len]
        return bytes(data_list)

    def duplicate_bytes(self, data: bytes) -> bytes:
        if not data:
            return data
        data_list = list(data)
        src_pos = random.randint(0, len(data_list) - 1)
        copy_len = random.randint(1, min(64, len(data_list) - src_pos))
        copied = data_list[src_pos:src_pos + copy_len]
        insert_pos = random.randint(0, len(data_list))
        data_list[insert_pos:insert_pos] = copied
        return bytes(data_list)

    def overwrite_bytes(self, data: bytes) -> bytes:
        if not data:
            return data
        data_list = list(data)
        overwrite_pos = random.randint(0, len(data_list) - 1)
        overwrite_len = random.randint(1, min(16, len(data_list) - overwrite_pos))
        for i in range(overwrite_len):
            data_list[overwrite_pos + i] = random.randint(0, 255)
        return bytes(data_list)

    def arithmetic_inc(self, data: bytes) -> bytes:
        if len(data) < 4:
            return data
        data_list = list(data)
        pos = random.randint(0, len(data_list) - 4)
        try:
            value = struct.unpack("<I", bytes(data_list[pos:pos + 4]))[0]
            value += random.randint(1, 10)
            new_bytes = struct.pack("<I", value)
            for i in range(4):
                data_list[pos + i] = new_bytes[i]
        except Exception:
            pass
        return bytes(data_list)

    def arithmetic_dec(self, data: bytes) -> bytes:
        if len(data) < 4:
            return data
        data_list = list(data)
        pos = random.randint(0, len(data_list) - 4)
        try:
            value = struct.unpack("<I", bytes(data_list[pos:pos + 4]))[0]
            value -= random.randint(1, 10)
            new_bytes = struct.pack("<I", value)
            for i in range(4):
                data_list[pos + i] = new_bytes[i]
        except Exception:
            pass
        return bytes(data_list)

    def replace_with_interesting(self, data: bytes) -> bytes:
        interesting_values = [
            b"\x00\x00\x00\x00",
            b"\xff\xff\xff\xff",
            b"\x00\x00\x00\x80",
            b"\xff\xff\xff\x7f",
            b"\x00\x00\x00\x00\x00\x00\x00\x00",
            b"\xff\xff\xff\xff\xff\xff\xff\xff",
            b"\x00\x00\x00\x00\x00\x00\xf0\x7f",
            b"\x00\x00\x00\x00\x00\x00\x08\xc0",
            b"\x01\x00\x00\x00",
            b"\xfe\xff\xff\xff",
        ]
        if not data:
            return data
        data_list = list(data)
        value = random.choice(interesting_values)
        pos = random.randint(0, max(0, len(data_list) - len(value)))
        for i in range(len(value)):
            if pos + i < len(data_list):
                data_list[pos + i] = value[i]
        return bytes(data_list)
