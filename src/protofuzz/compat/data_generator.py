import random
import struct
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union


class FieldType:
    INT32 = "int32"
    INT64 = "int64"
    FLOAT = "float"
    DOUBLE = "double"
    BOOL = "bool"
    STRING = "string"
    BYTES = "bytes"
    LIST_INT32 = "list_int32"
    LIST_STRING = "list_string"
    MAP_STRING_INT32 = "map_string_int32"
    NESTED = "nested"
    ENUM = "enum"

    ALL_TYPES = [
        INT32, INT64, FLOAT, DOUBLE, BOOL, STRING, BYTES,
        LIST_INT32, LIST_STRING, MAP_STRING_INT32, NESTED, ENUM,
    ]

    @staticmethod
    def get_description(ftype: str) -> str:
        descriptions = {
            FieldType.INT32: "32位整数",
            FieldType.INT64: "64位整数",
            FieldType.FLOAT: "单精度浮点数",
            FieldType.DOUBLE: "双精度浮点数",
            FieldType.BOOL: "布尔值",
            FieldType.STRING: "字符串",
            FieldType.BYTES: "二进制数据",
            FieldType.LIST_INT32: "整数列表",
            FieldType.LIST_STRING: "字符串列表",
            FieldType.MAP_STRING_INT32: "字符串到整数映射",
            FieldType.NESTED: "嵌套消息",
            FieldType.ENUM: "枚举值",
        }
        return descriptions.get(ftype, ftype)


@dataclass
class TestCase:
    field_type: str
    original_value: Any
    description: str = ""
    edge_case: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_type": self.field_type,
            "original_value": str(self.original_value),
            "description": self.description,
            "edge_case": self.edge_case,
        }


@dataclass
class SerializedData:
    protocol: str
    data: bytes
    source_language: str
    test_cases: List[TestCase] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol": self.protocol,
            "data_hex": self.data.hex()[:200],
            "data_length": len(self.data),
            "source_language": self.source_language,
            "test_cases": [tc.to_dict() for tc in self.test_cases],
        }


class CompatDataGenerator:
    def __init__(self, seed: int = None):
        if seed is not None:
            random.seed(seed)
        self.seed = seed

    def generate_int32_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.INT32, 0, "零值", edge_case=True))
        cases.append(TestCase(FieldType.INT32, 1, "正值"))
        cases.append(TestCase(FieldType.INT32, -1, "负值"))
        cases.append(TestCase(FieldType.INT32, 2147483647, "最大正值", edge_case=True))
        cases.append(TestCase(FieldType.INT32, -2147483648, "最小负值", edge_case=True))
        cases.append(TestCase(FieldType.INT32, random.randint(-1000000, 1000000), "随机值"))
        return cases

    def generate_int64_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.INT64, 0, "零值", edge_case=True))
        cases.append(TestCase(FieldType.INT64, 9223372036854775807, "最大正值", edge_case=True))
        cases.append(TestCase(FieldType.INT64, -9223372036854775808, "最小负值", edge_case=True))
        cases.append(TestCase(FieldType.INT64, random.randint(-1000000000000, 1000000000000), "随机值"))
        return cases

    def generate_float_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.FLOAT, 0.0, "零值", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, 1.5, "普通小数"))
        cases.append(TestCase(FieldType.FLOAT, -1.5, "负小数"))
        cases.append(TestCase(FieldType.FLOAT, 3.4028235e38, "最大正值", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, -3.4028235e38, "最小负值", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, 1.17549435e-38, "最小正值", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, float("inf"), "正无穷", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, float("-inf"), "负无穷", edge_case=True))
        cases.append(TestCase(FieldType.FLOAT, float("nan"), "非数字", edge_case=True))
        return cases

    def generate_double_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.DOUBLE, 0.0, "零值", edge_case=True))
        cases.append(TestCase(FieldType.DOUBLE, 1.234567890123456789, "高精度小数"))
        cases.append(TestCase(FieldType.DOUBLE, 1.7976931348623157e308, "最大正值", edge_case=True))
        cases.append(TestCase(FieldType.DOUBLE, float("nan"), "非数字", edge_case=True))
        return cases

    def generate_bool_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.BOOL, True, "真值"))
        cases.append(TestCase(FieldType.BOOL, False, "假值"))
        return cases

    def generate_string_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.STRING, "", "空字符串", edge_case=True))
        cases.append(TestCase(FieldType.STRING, "hello", "普通ASCII"))
        cases.append(TestCase(FieldType.STRING, "你好世界", "Unicode中文"))
        cases.append(TestCase(FieldType.STRING, "🌍🚀", "Emoji"))
        cases.append(TestCase(FieldType.STRING, "a" * 10000, "长字符串", edge_case=True))
        cases.append(TestCase(FieldType.STRING, "line1\nline2\twith\ttabs", "特殊控制字符"))
        return cases

    def generate_bytes_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.BYTES, b"", "空二进制", edge_case=True))
        cases.append(TestCase(FieldType.BYTES, b"hello world", "普通二进制"))
        cases.append(TestCase(FieldType.BYTES, bytes(range(256)), "所有字节值", edge_case=True))
        cases.append(TestCase(FieldType.BYTES, b"\x00\x01\x02\xff\xfe", "边界字节"))
        return cases

    def generate_list_int32_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.LIST_INT32, [], "空列表", edge_case=True))
        cases.append(TestCase(FieldType.LIST_INT32, [1, 2, 3, 4, 5], "普通列表"))
        cases.append(TestCase(FieldType.LIST_INT32, [random.randint(-1000, 1000) for _ in range(100)], "长列表", edge_case=True))
        cases.append(TestCase(FieldType.LIST_INT32, [0, 0, 0, 0], "重复零值"))
        return cases

    def generate_list_string_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.LIST_STRING, [], "空列表", edge_case=True))
        cases.append(TestCase(FieldType.LIST_STRING, ["a", "b", "c"], "普通字符串列表"))
        cases.append(TestCase(FieldType.LIST_STRING, ["", "", ""], "空字符串列表"))
        return cases

    def generate_map_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.MAP_STRING_INT32, {}, "空映射", edge_case=True))
        cases.append(TestCase(FieldType.MAP_STRING_INT32, {"a": 1, "b": 2, "c": 3}, "普通映射"))
        cases.append(TestCase(FieldType.MAP_STRING_INT32, {"key_with_long_name_" * 10: 42}, "长键名", edge_case=True))
        return cases

    def generate_nested_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.NESTED, {"id": 1, "name": "test"}, "单层嵌套"))
        cases.append(TestCase(
            FieldType.NESTED,
            {"level1": {"level2": {"level3": {"value": 42}}}},
            "三层嵌套",
            edge_case=True
        ))
        cases.append(TestCase(
            FieldType.NESTED,
            {"users": [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]},
            "嵌套列表"
        ))
        return cases

    def generate_enum_cases(self) -> List[TestCase]:
        cases = []
        cases.append(TestCase(FieldType.ENUM, 0, "枚举零值", edge_case=True))
        cases.append(TestCase(FieldType.ENUM, 1, "有效值"))
        cases.append(TestCase(FieldType.ENUM, 100, "未知枚举值", edge_case=True))
        cases.append(TestCase(FieldType.ENUM, -1, "负枚举值", edge_case=True))
        return cases

    def generate_all_test_cases(self, field_types: Optional[List[str]] = None) -> List[TestCase]:
        if field_types is None:
            field_types = FieldType.ALL_TYPES

        all_cases = []
        generators = {
            FieldType.INT32: self.generate_int32_cases,
            FieldType.INT64: self.generate_int64_cases,
            FieldType.FLOAT: self.generate_float_cases,
            FieldType.DOUBLE: self.generate_double_cases,
            FieldType.BOOL: self.generate_bool_cases,
            FieldType.STRING: self.generate_string_cases,
            FieldType.BYTES: self.generate_bytes_cases,
            FieldType.LIST_INT32: self.generate_list_int32_cases,
            FieldType.LIST_STRING: self.generate_list_string_cases,
            FieldType.MAP_STRING_INT32: self.generate_map_cases,
            FieldType.NESTED: self.generate_nested_cases,
            FieldType.ENUM: self.generate_enum_cases,
        }

        for ftype in field_types:
            if ftype in generators:
                all_cases.extend(generators[ftype]())

        return all_cases

    def generate_protobuf_message(self, test_cases: List[TestCase]) -> bytes:
        data = b""
        for i, tc in enumerate(test_cases, 1):
            field_num = i * 2
            if tc.field_type == FieldType.INT32:
                data += self._encode_proto_varint(field_num, 0, tc.original_value)
            elif tc.field_type == FieldType.INT64:
                data += self._encode_proto_varint(field_num, 0, tc.original_value & 0xFFFFFFFFFFFFFFFF)
            elif tc.field_type == FieldType.BOOL:
                data += self._encode_proto_varint(field_num, 0, 1 if tc.original_value else 0)
            elif tc.field_type == FieldType.STRING:
                str_bytes = tc.original_value.encode("utf-8")
                data += self._encode_proto_varint(field_num, 2, len(str_bytes))
                data += str_bytes
            elif tc.field_type == FieldType.BYTES:
                data += self._encode_proto_varint(field_num, 2, len(tc.original_value))
                data += tc.original_value
            elif tc.field_type == FieldType.FLOAT:
                tag = (field_num << 3) | 5
                data += struct.pack("<Bf", tag, tc.original_value) if len(struct.pack("<f", tc.original_value)) == 4 else b""
        return data

    def _encode_proto_varint(self, field_num: int, wire_type: int, value: int) -> bytes:
        tag = (field_num << 3) | wire_type
        result = []
        result.extend(self._to_varint(tag))
        result.extend(self._to_varint(value))
        return bytes(result)

    def _to_varint(self, value: int) -> List[int]:
        result = []
        while True:
            to_write = value & 0x7F
            value >>= 7
            if value:
                result.append(to_write | 0x80)
            else:
                result.append(to_write)
                break
        return result
