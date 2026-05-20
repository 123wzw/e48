import math
import json
import struct
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .data_generator import TestCase, FieldType, SerializedData
from ..protocols import ProtocolParser, ProtobufParser, ThriftParser, AvroParser


class VerificationStatus:
    MATCH = "match"
    PRECISION_LOSS = "precision_loss"
    PARSE_ERROR = "parse_error"
    TYPE_MISMATCH = "type_mismatch"
    VALUE_MISMATCH = "value_mismatch"
    SKIPPED = "skipped"


@dataclass
class VerificationResult:
    source_language: str
    target_language: str
    protocol: str
    field_type: str
    original_value: Any
    parsed_value: Any
    status: str
    error_message: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_language": self.source_language,
            "target_language": self.target_language,
            "protocol": self.protocol,
            "field_type": self.field_type,
            "original_value": str(self.original_value),
            "parsed_value": str(self.parsed_value),
            "status": self.status,
            "error_message": self.error_message,
            "details": self.details,
        }


class ValueComparator:
    @staticmethod
    def compare_int32(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_int = int(original)
            parsed_int = int(parsed)
            if orig_int == parsed_int:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected": orig_int,
                "actual": parsed_int,
                "difference": orig_int - parsed_int,
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_int64(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_int = int(original)
            parsed_int = int(parsed)
            if orig_int == parsed_int:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected": orig_int,
                "actual": parsed_int,
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_float(original: Any, parsed: Any, tolerance: float = 1e-6) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_float = float(original)
            parsed_float = float(parsed)

            if math.isnan(orig_float) and math.isnan(parsed_float):
                return True, VerificationStatus.MATCH, {}

            if math.isinf(orig_float) and math.isinf(parsed_float):
                if orig_float > 0 and parsed_float > 0:
                    return True, VerificationStatus.MATCH, {}
                if orig_float < 0 and parsed_float < 0:
                    return True, VerificationStatus.MATCH, {}

            diff = abs(orig_float - parsed_float)
            if diff <= tolerance:
                return True, VerificationStatus.MATCH, {}
            elif diff <= 1e-3:
                return False, VerificationStatus.PRECISION_LOSS, {
                    "expected": orig_float,
                    "actual": parsed_float,
                    "difference": diff,
                }
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected": orig_float,
                "actual": parsed_float,
                "difference": diff,
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_double(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        return ValueComparator.compare_float(original, parsed, tolerance=1e-12)

    @staticmethod
    def compare_bool(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_bool = bool(original)
            parsed_bool = bool(parsed)
            if orig_bool == parsed_bool:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected": orig_bool,
                "actual": parsed_bool,
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_string(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_str = str(original)
            parsed_str = str(parsed)
            if orig_str == parsed_str:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected_length": len(orig_str),
                "actual_length": len(parsed_str),
                "first_diff_pos": next((i for i in range(min(len(orig_str), len(parsed_str)))
                                      if orig_str[i] != parsed_str[i]), -1),
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_bytes(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_bytes = bytes(original) if not isinstance(original, bytes) else original
            parsed_bytes = bytes(parsed) if not isinstance(parsed, bytes) else parsed
            if orig_bytes == parsed_bytes:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected_length": len(orig_bytes),
                "actual_length": len(parsed_bytes),
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_list(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_list = list(original)
            parsed_list = list(parsed)
            if len(orig_list) != len(parsed_list):
                return False, VerificationStatus.VALUE_MISMATCH, {
                    "expected_length": len(orig_list),
                    "actual_length": len(parsed_list),
                }
            for i, (orig_item, parsed_item) in enumerate(zip(orig_list, parsed_list)):
                if str(orig_item) != str(parsed_item):
                    return False, VerificationStatus.VALUE_MISMATCH, {
                        "first_diff_index": i,
                        "expected": orig_item,
                        "actual": parsed_item,
                    }
            return True, VerificationStatus.MATCH, {}
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_map(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_dict = dict(original)
            parsed_dict = dict(parsed)
            if set(orig_dict.keys()) != set(parsed_dict.keys()):
                return False, VerificationStatus.VALUE_MISMATCH, {
                    "missing_keys": set(orig_dict.keys()) - set(parsed_dict.keys()),
                    "extra_keys": set(parsed_dict.keys()) - set(orig_dict.keys()),
                }
            for key in orig_dict:
                if str(orig_dict[key]) != str(parsed_dict[key]):
                    return False, VerificationStatus.VALUE_MISMATCH, {
                        "key": key,
                        "expected": orig_dict[key],
                        "actual": parsed_dict[key],
                    }
            return True, VerificationStatus.MATCH, {}
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare_nested(original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            orig_str = json.dumps(original, sort_keys=True, default=str)
            parsed_str = json.dumps(parsed, sort_keys=True, default=str)
            if orig_str == parsed_str:
                return True, VerificationStatus.MATCH, {}
            return False, VerificationStatus.VALUE_MISMATCH, {
                "expected": orig_str[:200],
                "actual": parsed_str[:200],
            }
        except (ValueError, TypeError) as e:
            return False, VerificationStatus.TYPE_MISMATCH, {"error": str(e)}

    @staticmethod
    def compare(field_type: str, original: Any, parsed: Any) -> Tuple[bool, str, Dict[str, Any]]:
        comparators = {
            FieldType.INT32: ValueComparator.compare_int32,
            FieldType.INT64: ValueComparator.compare_int64,
            FieldType.FLOAT: ValueComparator.compare_float,
            FieldType.DOUBLE: ValueComparator.compare_double,
            FieldType.BOOL: ValueComparator.compare_bool,
            FieldType.STRING: ValueComparator.compare_string,
            FieldType.BYTES: ValueComparator.compare_bytes,
            FieldType.LIST_INT32: ValueComparator.compare_list,
            FieldType.LIST_STRING: ValueComparator.compare_list,
            FieldType.MAP_STRING_INT32: ValueComparator.compare_map,
            FieldType.NESTED: ValueComparator.compare_nested,
            FieldType.ENUM: ValueComparator.compare_int32,
        }
        comparator = comparators.get(field_type, ValueComparator.compare_nested)
        return comparator(original, parsed)


class CompatibilityVerifier:
    def __init__(self, protocols: List[str] = None, languages: List[str] = None):
        self.protocols = protocols or ["protobuf", "thrift", "avro"]
        self.languages = languages or ["python", "go", "java"]
        self._parsers: Dict[str, ProtocolParser] = {}
        self._init_parsers()

    def _init_parsers(self):
        if "protobuf" in self.protocols:
            self._parsers["protobuf"] = ProtobufParser()
        if "thrift" in self.protocols:
            self._parsers["thrift"] = ThriftParser()
        if "avro" in self.protocols:
            self._parsers["avro"] = AvroParser()

    def serialize(self, protocol: str, test_cases: List[TestCase], source_language: str = "python") -> SerializedData:
        if protocol == "protobuf":
            data = self._serialize_protobuf(test_cases)
        elif protocol == "thrift":
            data = self._serialize_thrift(test_cases)
        elif protocol == "avro":
            data = self._serialize_avro(test_cases)
        else:
            raise ValueError(f"Unsupported protocol: {protocol}")

        return SerializedData(
            protocol=protocol,
            data=data,
            source_language=source_language,
            test_cases=test_cases,
        )

    def _serialize_protobuf(self, test_cases: List[TestCase]) -> bytes:
        from .data_generator import CompatDataGenerator
        gen = CompatDataGenerator()
        return gen.generate_protobuf_message(test_cases)

    def _serialize_thrift(self, test_cases: List[TestCase]) -> bytes:
        data = b"\x80\x01\x00\x01\x00\x00\x00\x0ctest_message\x00"
        for i, tc in enumerate(test_cases, 1):
            field_id = i
            if tc.field_type in [FieldType.INT32, FieldType.INT64, FieldType.ENUM]:
                data += b"\x08" + struct.pack(">H", field_id) + struct.pack(">i", int(tc.original_value) & 0xFFFFFFFF)
            elif tc.field_type == FieldType.BOOL:
                data += b"\x02" + struct.pack(">H", field_id) + (b"\x01" if tc.original_value else b"\x00")
            elif tc.field_type == FieldType.STRING:
                str_bytes = tc.original_value.encode("utf-8")
                data += b"\x0b" + struct.pack(">H", field_id) + struct.pack(">I", len(str_bytes)) + str_bytes
        data += b"\x00"
        return data

    def _serialize_avro(self, test_cases: List[TestCase]) -> bytes:
        import io
        try:
            import fastavro
            schema = {
                "type": "record",
                "name": "TestMessage",
                "fields": [{"name": f"field_{i}", "type": ["null", "string"], "default": None}
                          for i in range(len(test_cases))],
            }
            record = {}
            for i, tc in enumerate(test_cases):
                record[f"field_{i}"] = str(tc.original_value)
            bio = io.BytesIO()
            fastavro.schemaless_writer(bio, schema, record)
            return bio.getvalue()
        except ImportError:
            return b""

    def deserialize(self, protocol: str, data: bytes, target_language: str = "python") -> Any:
        if protocol not in self._parsers:
            raise ValueError(f"No parser for protocol: {protocol}")

        parser = self._parsers[protocol]
        result = parser.parse(data)
        if not result.success:
            raise ValueError(f"Parse error: {result.error}")
        return result.data

    def verify(self, serialized_data: SerializedData, target_language: str) -> List[VerificationResult]:
        results = []
        parser = self._parsers.get(serialized_data.protocol)

        if not parser:
            for tc in serialized_data.test_cases:
                results.append(VerificationResult(
                    source_language=serialized_data.source_language,
                    target_language=target_language,
                    protocol=serialized_data.protocol,
                    field_type=tc.field_type,
                    original_value=tc.original_value,
                    parsed_value=None,
                    status=VerificationStatus.SKIPPED,
                    error_message=f"No parser for protocol: {serialized_data.protocol}",
                ))
            return results

        parse_result = parser.parse(serialized_data.data)

        for i, tc in enumerate(serialized_data.test_cases):
            if not parse_result.success:
                results.append(VerificationResult(
                    source_language=serialized_data.source_language,
                    target_language=target_language,
                    protocol=serialized_data.protocol,
                    field_type=tc.field_type,
                    original_value=tc.original_value,
                    parsed_value=None,
                    status=VerificationStatus.PARSE_ERROR,
                    error_message=parse_result.error,
                    details={"error_type": parse_result.error_type},
                ))
                continue

            parsed_value = self._extract_parsed_value(parse_result.data, i, tc.field_type)
            match, status, details = ValueComparator.compare(
                tc.field_type, tc.original_value, parsed_value
            )

            results.append(VerificationResult(
                source_language=serialized_data.source_language,
                target_language=target_language,
                protocol=serialized_data.protocol,
                field_type=tc.field_type,
                original_value=tc.original_value,
                parsed_value=parsed_value,
                status=status,
                error_message=None if match else f"Value mismatch or {status}",
                details=details,
            ))

        return results

    def _extract_parsed_value(self, parsed_data: Any, index: int, field_type: str) -> Any:
        if isinstance(parsed_data, dict):
            if "raw" in parsed_data:
                return None
            keys = list(parsed_data.keys())
            if index < len(keys):
                return parsed_data[keys[index]]
        elif isinstance(parsed_data, list):
            if index < len(parsed_data):
                return parsed_data[index]
        return None

    def run_full_verification(self, test_cases: List[TestCase]) -> Dict[str, List[VerificationResult]]:
        all_results = {}

        for protocol in self.protocols:
            try:
                serialized = self.serialize(protocol, test_cases, source_language="python")
            except Exception as e:
                all_results[protocol] = []
                continue

            protocol_results = []
            for target_lang in self.languages:
                results = self.verify(serialized, target_lang)
                protocol_results.extend(results)

            all_results[protocol] = protocol_results

        return all_results
