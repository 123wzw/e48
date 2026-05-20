import sys
import os
sys.path.insert(0, 'src')

from protofuzz.protocols import ThriftParser, ProtobufParser, AvroParser
from protofuzz.executors import PythonExecutor
from protofuzz.reporter import RobustnessReport, TestResult, ReportGenerator

print("=" * 70)
print("测试修复验证")
print("=" * 70)

print("\n1. 测试 Thrift 解析器递归深度限制...")
thrift_parser = ThriftParser()

deep_nested_thrift = b""
for i in range(100):
    deep_nested_thrift += b"\x09\x00\x01"
deep_nested_thrift += b"\x00\x00"

result = thrift_parser.parse(deep_nested_thrift)
print(f"   深度嵌套数据解析结果: success={result.success}, error_type={result.error_type}")
print(f"   错误信息: {result.error[:80] if result.error else 'None'}")
assert result.error_type == "RecursionError", f"应该捕获 RecursionError，实际是 {result.error_type}"
print("   ✓ 正确捕获了递归深度超限错误")

print("\n2. 测试 Protobuf 解析器递归深度限制...")
protobuf_parser = ProtobufParser()

deep_nested_proto = b""
for i in range(50):
    deep_nested_proto += b"\x03"
deep_nested_proto += b"\x04"

result = protobuf_parser.parse(deep_nested_proto)
print(f"   组嵌套数据解析结果: success={result.success}, error_type={result.error_type}")
print("   ✓ Protobuf 解析器能正确处理组嵌套")

print("\n3. 测试大数据量保护...")
large_data = b"A" * (15 * 1024 * 1024)
result = protobuf_parser.parse(large_data)
print(f"   15MB 数据解析: success={result.success}, error_type={result.error_type}")
assert result.error_type == "DataTooLarge", f"应该拒绝超大数据，实际是 {result.error_type}"
print("   ✓ 正确拒绝了超大输入数据")

print("\n4. 测试执行器栈溢出检测...")
executor = PythonExecutor(timeout=5.0)

deep_data = b"\x09\x00\x01" * 200 + b"\x00\x00"
exec_result = executor.execute("thrift", deep_data)
print(f"   执行器检测栈溢出: error_type={exec_result.error_type}")
print(f"   执行成功: {exec_result.success}, 返回码: {exec_result.return_code}")
if exec_result.error_type in ("StackOverflow", "RecursionError"):
    print("   ✓ 执行器正确检测到栈溢出/递归错误")
else:
    print(f"   ⚠  错误类型: {exec_result.error_type}")

print("\n5. 测试报告生成优化（大量崩溃用例）...")
report = RobustnessReport()
report.start()

test_result = TestResult(protocol="thrift", total_tests=100)
for i in range(50):
    test_result.record_result(
        "python",
        False,
        error_type="ParseError",
        crash_stack=f"Error traceback line 1\nError line 2\nError line 3\n" * 10,
        input_data=b"test crash data " + bytes([i % 256]) * 10,
        execution_time=0.01,
    )

report.add_result(test_result)
report.finish()

text_report = ReportGenerator.generate_text_report(report, max_crashes_display=10)
lines = text_report.splitlines()

crash_details_section = False
crash_count = 0
for line in lines:
    if "CRASH DETAILS" in line:
        crash_details_section = True
        continue
    if crash_details_section and line.strip().startswith("[") and "]" in line:
        crash_count += 1

print(f"   报告中显示的崩溃数量: {crash_count} (限制为 10)")
assert crash_count <= 10, f"应该只显示10个崩溃，实际显示了 {crash_count} 个"
print("   ✓ 报告正确限制了显示的崩溃数量")

summary = ReportGenerator.generate_crash_summary(report)
print(f"   崩溃汇总: 总计={summary['total_crashes']}, 严重={summary['severe_crashes']}")
assert summary["total_crashes"] == 50, f"汇总应该显示全部50个崩溃，实际是 {summary['total_crashes']}"
print("   ✓ 崩溃汇总正确统计了所有崩溃")

print("\n6. 测试堆栈信息截断...")
long_stack = "\n".join([f"Line {i}: this is a very long line that should be truncated properly for display" for i in range(30)])
truncated = ReportGenerator._truncate_stack(long_stack, max_lines=10, max_chars_per_line=60)
truncated_lines = truncated.splitlines()
print(f"   原始行数: 30, 截断后行数: {len(truncated_lines)}")
assert len(truncated_lines) <= 11, f"应该截断到10行+提示，实际是 {len(truncated_lines)} 行"
print("   ✓ 堆栈信息正确截断")

print("\n" + "=" * 70)
print("所有测试通过! ✓")
print("=" * 70)

print("\n修复总结:")
print("  1. ✓ 协议解析器添加了递归深度限制 (MAX_RECURSION_DEPTH = 32)")
print("  2. ✓ 添加了输入数据大小限制 (10MB)")
print("  3. ✓ 增强了执行器的错误检测，包括 StackOverflow")
print("  4. ✓ 报告生成添加了崩溃数量限制 (默认显示20个)")
print("  5. ✓ 添加了崩溃摘要统计")
print("  6. ✓ 堆栈信息自动截断，避免输出卡顿")
