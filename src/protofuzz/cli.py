import os
import sys
import click
from datetime import datetime
from typing import List

from .fuzzer import DataGenerator, Mutator
from .executors import PythonExecutor, GoExecutor, JavaExecutor
from .reporter import RobustnessReport, TestResult, ReportGenerator
from .compat import (
    CompatDataGenerator,
    CompatibilityVerifier,
    CompatibilityMatrix,
    MatrixRenderer,
    FieldType,
)

SUPPORTED_PROTOCOLS = ["protobuf", "thrift", "avro"]
SUPPORTED_LANGUAGES = ["python", "go", "java"]


class FuzzTester:
    def __init__(
        self,
        protocols: List[str],
        languages: List[str],
        iterations: int = 100,
        timeout: float = 5.0,
        seed: int = None,
        output_dir: str = "reports",
        max_crashes_display: int = 20,
        show_all_crashes: bool = False,
        show_stack: bool = True,
    ):
        self.protocols = protocols
        self.languages = languages
        self.iterations = iterations
        self.timeout = timeout
        self.seed = seed
        self.output_dir = output_dir
        self.max_crashes_display = max_crashes_display
        self.show_all_crashes = show_all_crashes
        self.show_stack = show_stack

        self.generator = DataGenerator(seed=seed)
        self.mutator = Mutator(seed=seed)
        self.executors = {}
        self.report = RobustnessReport()

        os.makedirs(output_dir, exist_ok=True)

    def initialize_executors(self):
        if "python" in self.languages:
            try:
                self.executors["python"] = PythonExecutor(timeout=self.timeout)
                click.echo("✓ Python executor initialized")
            except Exception as e:
                click.echo(f"✗ Failed to initialize Python executor: {e}")

        if "go" in self.languages:
            try:
                self.executors["go"] = GoExecutor(timeout=self.timeout)
                if self.executors["go"]._binary_path:
                    click.echo("✓ Go executor initialized")
                else:
                    click.echo("⚠ Go executor not available (go compiler not found)")
                    del self.executors["go"]
            except Exception as e:
                click.echo(f"⚠ Failed to initialize Go executor: {e}")

        if "java" in self.languages:
            try:
                self.executors["java"] = JavaExecutor(timeout=self.timeout)
                if self.executors["java"]._class_path:
                    click.echo("✓ Java executor initialized")
                else:
                    click.echo("⚠ Java executor not available (javac not found)")
                    del self.executors["java"]
            except Exception as e:
                click.echo(f"⚠ Failed to initialize Java executor: {e}")

    def run_tests(self):
        self.report.start()
        click.echo(f"\nStarting fuzz testing with {self.iterations} iterations per protocol...")

        for protocol in self.protocols:
            click.echo(f"\n{'='*60}")
            click.echo(f"Testing protocol: {protocol.upper()}")
            click.echo(f"{'='*60}")

            result = TestResult(protocol=protocol, total_tests=self.iterations)
            test_data = self.generator.generate_fuzzed_data(count=self.iterations, protocol=protocol)

            with click.progressbar(length=self.iterations, label="Testing") as bar:
                for i, data in enumerate(test_data):
                    for lang_name, executor in self.executors.items():
                        exec_result = executor.execute(protocol, data)

                        result.record_result(
                            language=lang_name,
                            success=exec_result.success,
                            error_type=exec_result.error_type,
                            crash_stack=exec_result.crash_stack,
                            input_data=data,
                            execution_time=exec_result.execution_time,
                        )

                        if not exec_result.success and exec_result.error_type in ["SegFault", "Abort", "Panic"]:
                            click.echo(f"\n  ⚠ CRASH detected: {lang_name} - {exec_result.error_type}")
                            click.echo(f"    Input (hex): {data.hex()[:60]}...")

                    bar.update(1)

            self.report.add_result(result)
            self._print_protocol_summary(result)

        self.report.finish()
        click.echo(f"\n{'='*60}")
        click.echo("Testing complete!")
        click.echo(f"{'='*60}")

        return self.report

    def _print_protocol_summary(self, result: TestResult):
        click.echo(f"\n  Summary for {result.protocol.upper()}:")
        for lang in set(result.successes.keys()) | set(result.failures.keys()):
            success = result.successes.get(lang, 0)
            failure = result.failures.get(lang, 0)
            rate = result.get_success_rate(lang)
            click.echo(f"    {lang.upper():8s}: {success}/{success+failure} passed ({rate:.1f}%)")
            if result.crashes:
                lang_crashes = [c for c in result.crashes if c.language == lang]
                if lang_crashes:
                    click.echo(f"      Crashes: {len(lang_crashes)}")

    def save_reports(self):
        timestamp = self.report.start_time.strftime("%Y%m%d_%H%M%S") if self.report.start_time else "report"

        max_crashes = 1000000 if self.show_all_crashes else self.max_crashes_display
        text_report = ReportGenerator.generate_text_report(
            self.report,
            max_crashes_display=max_crashes,
            show_stack=self.show_stack,
        )
        text_path = os.path.join(self.output_dir, f"report_{timestamp}.txt")
        with open(text_path, "w", encoding="utf-8") as f:
            f.write(text_report)
        click.echo(f"\nText report saved to: {text_path}")

        json_path = os.path.join(self.output_dir, f"report_{timestamp}.json")
        ReportGenerator.generate_json_report(self.report, json_path)
        click.echo(f"JSON report saved to: {json_path}")

        crash_dir = os.path.join(self.output_dir, f"crashes_{timestamp}")
        ReportGenerator.save_crash_inputs(self.report, crash_dir)
        total_crashes = sum(len(r.crashes) for r in self.report.test_results.values())
        if total_crashes > 0:
            click.echo(f"Crash inputs saved to: {crash_dir} ({min(total_crashes, 1000)} files)")

        click.echo(f"\n{text_report}")


@click.group()
@click.version_option()
def cli():
    """序列化协议安全测试工具 - ProtoFuzz

    支持对 Protobuf、Thrift、Avro 等协议进行模糊测试，
    测试不同语言解析库的健壮性。
    """
    pass


@cli.command()
@click.option("--protocol", "-p", type=click.Choice(SUPPORTED_PROTOCOLS),
              help="指定要测试的协议")
@click.option("--all", "-a", "test_all", is_flag=True,
              help="测试所有支持的协议")
@click.option("--language", "-l", multiple=True, type=click.Choice(SUPPORTED_LANGUAGES),
              default=["python"], help="指定测试的语言（可多次指定）")
@click.option("--iterations", "-n", default=100, show_default=True,
              help="每个协议的测试迭代次数")
@click.option("--timeout", "-t", default=5.0, show_default=True,
              help="单个测试的超时时间（秒）")
@click.option("--seed", "-s", type=int, help="随机种子")
@click.option("--output", "-o", default="reports", show_default=True,
              help="报告输出目录")
@click.option("--quiet", "-q", is_flag=True, help="静默模式，减少输出")
@click.option("--max-crashes-display", default=20, show_default=True,
              help="报告中显示的最大崩溃数量")
@click.option("--show-all-crashes", is_flag=True,
              help="显示所有崩溃（可能导致输出卡顿）")
@click.option("--no-stack", is_flag=True,
              help="不显示崩溃堆栈信息")
def run(protocol, test_all, language, iterations, timeout, seed, output, quiet,
        max_crashes_display, show_all_crashes, no_stack):
    """运行模糊测试"""

    if test_all:
        protocols = SUPPORTED_PROTOCOLS
    elif protocol:
        protocols = [protocol]
    else:
        raise click.UsageError("请指定 --protocol 或 --all")

    languages = list(language) if language else ["python"]

    if not quiet:
        click.echo("ProtoFuzz - 序列化协议安全测试工具")
        click.echo(f"Protocols: {', '.join(p.upper() for p in protocols)}")
        click.echo(f"Languages: {', '.join(l.upper() for l in languages)}")
        click.echo(f"Iterations: {iterations}")
        click.echo("")

    tester = FuzzTester(
        protocols=protocols,
        languages=languages,
        iterations=iterations,
        timeout=timeout,
        seed=seed,
        output_dir=output,
        max_crashes_display=max_crashes_display,
        show_all_crashes=show_all_crashes,
        show_stack=not no_stack,
    )

    tester.initialize_executors()

    if not tester.executors:
        click.echo("\n错误: 没有可用的执行器，请检查依赖安装")
        sys.exit(1)

    report = tester.run_tests()
    tester.save_reports()


@cli.command()
@click.option("--report-dir", "-d", default="reports", show_default=True,
              help="报告目录")
@click.option("--latest", is_flag=True, help="显示最新报告")
def report(report_dir, latest):
    """查看测试报告"""
    if not os.path.exists(report_dir):
        click.echo(f"报告目录不存在: {report_dir}")
        return

    reports = [f for f in os.listdir(report_dir) if f.startswith("report_") and f.endswith(".txt")]
    if not reports:
        click.echo("未找到报告文件")
        return

    reports.sort(reverse=True)

    if latest or len(reports) == 1:
        report_file = reports[0]
        click.echo(f"显示最新报告: {report_file}\n")
    else:
        click.echo("可用报告:")
        for i, r in enumerate(reports[:10], 1):
            click.echo(f"  {i}. {r}")
        choice = click.prompt("选择报告编号", type=int, default=1)
        if 1 <= choice <= len(reports):
            report_file = reports[choice - 1]
        else:
            click.echo("无效选择")
            return

    with open(os.path.join(report_dir, report_file), "r") as f:
        click.echo(f.read())


@cli.command()
def list_protocols():
    """列出支持的协议"""
    click.echo("支持的序列化协议:")
    for p in SUPPORTED_PROTOCOLS:
        click.echo(f"  - {p.upper()}")


@cli.command()
def list_languages():
    """列出支持的语言"""
    click.echo("支持的解析语言:")
    for l in SUPPORTED_LANGUAGES:
        click.echo(f"  - {l.upper()}")


@cli.command()
@click.option("--protocol", "-p", type=click.Choice(SUPPORTED_PROTOCOLS),
              help="指定要测试的协议")
@click.option("--all", "-a", "test_all", is_flag=True,
              help="测试所有支持的协议")
@click.option("--field-type", "-f", multiple=True, type=click.Choice(FieldType.ALL_TYPES),
              help="指定测试的字段类型（可多次指定，默认测试所有类型）")
@click.option("--output", "-o", default="reports", show_default=True,
              help="报告输出目录")
@click.option("--html/--no-html", default=True, show_default=True,
              help="生成 HTML 热力图报告")
@click.option("--show-details", is_flag=True,
              help="显示详细的问题分析")
def compat(protocol, test_all, field_type, output, html, show_details):
    """跨语言兼容性测试 - 验证不同语言解析库的数据一致性"""

    if test_all:
        protocols = SUPPORTED_PROTOCOLS
    elif protocol:
        protocols = [protocol]
    else:
        raise click.UsageError("请指定 --protocol 或 --all")

    click.echo("=" * 80)
    click.echo("ProtoFuzz - 跨语言兼容性测试")
    click.echo("=" * 80)
    click.echo("")
    click.echo(f"测试协议: {', '.join(p.upper() for p in protocols)}")
    if field_type:
        click.echo(f"字段类型: {', '.join(field_type)}")
    else:
        click.echo("字段类型: 所有类型")
    click.echo("")

    os.makedirs(output, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    generator = CompatDataGenerator(seed=42)
    test_cases = generator.generate_all_test_cases(
        field_types=list(field_type) if field_type else None
    )
    click.echo(f"生成了 {len(test_cases)} 个测试用例")
    click.echo("")

    matrix = CompatibilityMatrix(languages=SUPPORTED_LANGUAGES)
    verifier = CompatibilityVerifier(protocols=protocols)

    with click.progressbar(length=len(protocols) * len(SUPPORTED_LANGUAGES),
                          label="运行兼容性测试") as bar:
        for proto in protocols:
            try:
                serialized = verifier.serialize(proto, test_cases, source_language="python")
            except Exception as e:
                click.echo(f"\n  ⚠  序列化 {proto} 失败: {e}")
                for _ in range(len(SUPPORTED_LANGUAGES)):
                    bar.update(1)
                continue

            for target_lang in SUPPORTED_LANGUAGES:
                try:
                    results = verifier.verify(serialized, target_lang)
                    for result in results:
                        matrix.add_result(result)
                except Exception as e:
                    click.echo(f"\n  ⚠  验证 {proto} -> {target_lang} 失败: {e}")
                bar.update(1)

    click.echo("")
    click.echo("测试完成!")
    click.echo("")

    summary = MatrixRenderer.render_summary(matrix)
    click.echo(summary)

    if show_details:
        details = MatrixRenderer.render_detailed_issues(matrix)
        click.echo(details)

    heatmap = MatrixRenderer.render_heatmap(matrix)
    text_path = os.path.join(output, f"compat_report_{timestamp}.txt")
    with open(text_path, "w", encoding="utf-8") as f:
        f.write(summary)
        f.write("\n")
        f.write(heatmap)
        if show_details:
            f.write("\n")
            f.write(details)
    click.echo(f"文本报告已保存到: {text_path}")

    json_path = os.path.join(output, f"compat_report_{timestamp}.json")
    MatrixRenderer.generate_json_report(matrix, json_path)
    click.echo(f"JSON 报告已保存到: {json_path}")

    if html:
        html_path = os.path.join(output, f"compat_heatmap_{timestamp}.html")
        MatrixRenderer.generate_html_heatmap(matrix, html_path)
        click.echo(f"HTML 热力图已保存到: {html_path}")

    click.echo("")
    click.echo(heatmap)


if __name__ == "__main__":
    cli()
