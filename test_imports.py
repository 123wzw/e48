import sys
sys.path.insert(0, 'src')

print("Testing imports...")

try:
    from protofuzz.fuzzer import DataGenerator, Mutator
    print("✓ fuzzer module imported")
except Exception as e:
    print(f"✗ fuzzer module failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from protofuzz.protocols import ProtobufParser, ThriftParser, AvroParser
    print("✓ protocols module imported")
except Exception as e:
    print(f"✗ protocols module failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from protofuzz.executors import PythonExecutor
    print("✓ executors module imported")
except Exception as e:
    print(f"✗ executors module failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from protofuzz.reporter import RobustnessReport, ReportGenerator
    print("✓ reporter module imported")
except Exception as e:
    print(f"✗ reporter module failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from protofuzz.cli import cli
    print("✓ cli module imported")
except Exception as e:
    print(f"✗ cli module failed: {e}")
    import traceback
    traceback.print_exc()

print("\nAll imports tested!")
