import sys
import os
sys.path.insert(0, 'src')

from protofuzz.fuzzer import DataGenerator, Mutator
from protofuzz.protocols import ProtobufParser, ThriftParser, AvroParser
from protofuzz.executors import PythonExecutor
from protofuzz.reporter import RobustnessReport, TestResult, ReportGenerator

print("=" * 60)
print("ProtoFuzz - 端到端功能测试")
print("=" * 60)

print("\n1. 测试数据生成器...")
generator = DataGenerator(seed=42)
test_data = generator.generate_fuzzed_data(count=10, protocol="protobuf")
print(f"   生成了 {len(test_data)} 个测试数据")
print(f"   第一个数据 (hex): {test_data[0].hex()[:40]}...")

print("\n2. 测试变异器...")
mutator = Mutator(seed=42)
original = b"test data 12345"
mutated = mutator.mutate(original, mutation_count=2)
print(f"   原始: {original.hex()}")
print(f"   变异: {mutated.hex()}")

print("\n3. 测试协议解析器...")

print("\n   Protobuf 解析器:")
protobuf_parser = ProtobufParser()
result = protobuf_parser.parse(b"\x08\x96\x01")
print(f"     解析结果: success={result.success}, error_type={result.error_type}")

print("\n   Thrift 解析器:")
thrift_parser = ThriftParser()
result = thrift_parser.parse(b"\x80\x01\x00\x01\x00\x00\x00\x04test\x00\x00")
print(f"     解析结果: success={result.success}, error_type={result.error_type}")

print("\n   Avro 解析器:")
avro_parser = AvroParser()
result = avro_parser.parse(b"\x04\x06foo\x06bar\x00")
print(f"     解析结果: success={result.success}, error_type={result.error_type}")

print("\n4. 测试 Python 执行器...")
executor = PythonExecutor(timeout=5.0)
print(f"   执行器初始化: {'成功' if executor._script_path else '失败'}")

if executor._script_path:
    test_input = b"\x08\x96\x01"
    result = executor.execute("protobuf", test_input)
    print(f"   执行结果: success={result.success}, return_code={result.return_code}")
    print(f"   执行时间: {result.execution_time:.4f}s")
    if result.error_type:
        print(f"   错误类型: {result.error_type}")

print("\n5. 测试报告生成...")
report = RobustnessReport()
report.start()

test_result = TestResult(protocol="protobuf", total_tests=5)
test_result.record_result("python", True, execution_time=0.01)
test_result.record_result("python", True, execution_time=0.02)
test_result.record_result("python", False, error_type="ParseError", 
                          crash_stack="Test error", input_data=b"test", execution_time=0.01)
test_result.record_result("python", True, execution_time=0.01)
test_result.record_result("python", True, execution_time=0.02)

report.add_result(test_result)
report.finish()

print("\n   生成文本报告:")
text_report = ReportGenerator.generate_text_report(report)
for line in text_report.splitlines()[:25]:
    print(f"   {line}")

os.makedirs("test_reports", exist_ok=True)
ReportGenerator.generate_json_report(report, "test_reports/test_report.json")
print(f"\n   JSON 报告已保存到: test_reports/test_report.json")

print("\n" + "=" * 60)
print("所有测试完成!")
print("=" * 60)
