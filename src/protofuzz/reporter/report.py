import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from collections import defaultdict


class CrashInfo:
    def __init__(
        self,
        language: str,
        protocol: str,
        error_type: str,
        crash_stack: str,
        input_data: bytes,
        execution_time: float,
    ):
        self.language = language
        self.protocol = protocol
        self.error_type = error_type
        self.crash_stack = crash_stack
        self.input_data = input_data
        self.execution_time = execution_time
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "language": self.language,
            "protocol": self.protocol,
            "error_type": self.error_type,
            "crash_stack": self.crash_stack,
            "input_hex": self.input_data.hex()[:200],
            "input_length": len(self.input_data),
            "execution_time": self.execution_time,
            "timestamp": self.timestamp,
        }


class TestResult:
    def __init__(self, protocol: str, total_tests: int = 0):
        self.protocol = protocol
        self.total_tests = total_tests
        self.successes: Dict[str, int] = defaultdict(int)
        self.failures: Dict[str, int] = defaultdict(int)
        self.crashes: List[CrashInfo] = []
        self.execution_times: Dict[str, List[float]] = defaultdict(list)
        self.error_types: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    def record_result(
        self,
        language: str,
        success: bool,
        error_type: str = None,
        crash_stack: str = None,
        input_data: bytes = None,
        execution_time: float = 0.0,
    ):
        if success:
            self.successes[language] += 1
        else:
            self.failures[language] += 1
            if error_type:
                self.error_types[language][error_type] += 1
            if crash_stack and input_data is not None:
                self.crashes.append(
                    CrashInfo(
                        language=language,
                        protocol=self.protocol,
                        error_type=error_type or "Unknown",
                        crash_stack=crash_stack,
                        input_data=input_data,
                        execution_time=execution_time,
                    )
                )

        if execution_time > 0:
            self.execution_times[language].append(execution_time)

    def get_success_rate(self, language: str) -> float:
        total = self.successes[language] + self.failures[language]
        if total == 0:
            return 0.0
        return (self.successes[language] / total) * 100

    def get_avg_execution_time(self, language: str) -> float:
        times = self.execution_times[language]
        if not times:
            return 0.0
        return sum(times) / len(times)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol": self.protocol,
            "total_tests": self.total_tests,
            "successes": dict(self.successes),
            "failures": dict(self.failures),
            "success_rates": {lang: self.get_success_rate(lang) for lang in self.successes.keys() | self.failures.keys()},
            "avg_execution_times": {lang: self.get_avg_execution_time(lang) for lang in self.execution_times.keys()},
            "error_types": {lang: dict(errors) for lang, errors in self.error_types.items()},
            "crashes": [crash.to_dict() for crash in self.crashes],
        }


class RobustnessScore:
    def __init__(self, language: str, score: float, grade: str, details: Dict[str, Any]):
        self.language = language
        self.score = score
        self.grade = grade
        self.details = details

    def to_dict(self) -> Dict[str, Any]:
        return {
            "language": self.language,
            "score": round(self.score, 2),
            "grade": self.grade,
            "details": self.details,
        }


class RobustnessReport:
    def __init__(self):
        self.test_results: Dict[str, TestResult] = {}
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None

    def start(self):
        self.start_time = datetime.now()

    def finish(self):
        self.end_time = datetime.now()

    def add_result(self, result: TestResult):
        self.test_results[result.protocol] = result

    def calculate_robustness_scores(self) -> Dict[str, RobustnessScore]:
        scores: Dict[str, RobustnessScore] = {}

        all_languages = set()
        for result in self.test_results.values():
            all_languages.update(result.successes.keys())
            all_languages.update(result.failures.keys())

        for language in all_languages:
            total_success = 0
            total_tests = 0
            total_crashes = 0
            total_severe_crashes = 0
            avg_time = 0.0

            for result in self.test_results.values():
                success = result.successes.get(language, 0)
                failure = result.failures.get(language, 0)
                total_success += success
                total_tests += success + failure

                for crash in result.crashes:
                    if crash.language == language:
                        total_crashes += 1
                        if crash.error_type in ["SegFault", "Abort", "Panic", "AssertionFailure", "MemoryError"]:
                            total_severe_crashes += 1

                lang_times = result.execution_times.get(language, [])
                if lang_times:
                    avg_time += sum(lang_times) / len(lang_times)

            if self.test_results:
                avg_time /= len(self.test_results)

            if total_tests == 0:
                success_rate = 0.0
            else:
                success_rate = (total_success / total_tests) * 100

            crash_penalty = total_severe_crashes * 20 + total_crashes * 5
            time_penalty = max(0, (avg_time - 0.5) * 50)

            score = max(0, 100 - crash_penalty - time_penalty)
            score = min(100, score)

            if score >= 90:
                grade = "A"
            elif score >= 80:
                grade = "B"
            elif score >= 70:
                grade = "C"
            elif score >= 60:
                grade = "D"
            else:
                grade = "F"

            scores[language] = RobustnessScore(
                language=language,
                score=score,
                grade=grade,
                details={
                    "total_tests": total_tests,
                    "success_rate": round(success_rate, 2),
                    "total_crashes": total_crashes,
                    "severe_crashes": total_severe_crashes,
                    "avg_execution_time": round(avg_time, 4),
                },
            )

        return scores

    def to_dict(self) -> Dict[str, Any]:
        scores = self.calculate_robustness_scores()
        return {
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": (self.end_time - self.start_time).total_seconds() if self.start_time and self.end_time else 0,
            "test_results": {protocol: result.to_dict() for protocol, result in self.test_results.items()},
            "robustness_scores": {lang: score.to_dict() for lang, score in scores.items()},
        }


class ReportGenerator:
    @staticmethod
    def _truncate_stack(stack: str, max_lines: int = 20, max_chars_per_line: int = 200) -> str:
        lines = stack.splitlines()
        truncated = []
        for line in lines[:max_lines]:
            if len(line) > max_chars_per_line:
                line = line[:max_chars_per_line] + "..."
            truncated.append(line)
        if len(lines) > max_lines:
            truncated.append(f"... [+{len(lines) - max_lines} more lines]")
        return "\n".join(truncated)

    @staticmethod
    def generate_crash_summary(report: RobustnessReport) -> Dict[str, Any]:
        all_crashes = []
        for result in report.test_results.values():
            all_crashes.extend(result.crashes)

        summary = {
            "total_crashes": len(all_crashes),
            "by_protocol": defaultdict(int),
            "by_language": defaultdict(int),
            "by_error_type": defaultdict(int),
            "severe_crashes": 0,
        }

        severe_types = {"SegFault", "Abort", "Panic", "StackOverflow", "AssertionFailure", "MemoryError"}
        for crash in all_crashes:
            summary["by_protocol"][crash.protocol] += 1
            summary["by_language"][crash.language] += 1
            summary["by_error_type"][crash.error_type] += 1
            if crash.error_type in severe_types:
                summary["severe_crashes"] += 1

        return dict(summary)

    @staticmethod
    def generate_text_report(
        report: RobustnessReport,
        max_crashes_display: int = 20,
        max_stack_lines: int = 15,
        show_stack: bool = True,
    ) -> str:
        lines = []
        lines.append("=" * 80)
        lines.append("PROTOCOL PARSER ROBUSTNESS TEST REPORT")
        lines.append("=" * 80)
        lines.append("")

        if report.start_time and report.end_time:
            lines.append(f"Test started:  {report.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
            lines.append(f"Test finished: {report.end_time.strftime('%Y-%m-%d %H:%M:%S')}")
            duration = (report.end_time - report.start_time).total_seconds()
            lines.append(f"Duration:      {duration:.2f} seconds")
            lines.append("")

        lines.append("-" * 80)
        lines.append("ROBUSTNESS SCORES")
        lines.append("-" * 80)
        lines.append("")

        scores = report.calculate_robustness_scores()
        for lang, score in sorted(scores.items(), key=lambda x: x[1].score, reverse=True):
            lines.append(f"  {lang.upper():10s}  Score: {score.score:6.2f}  Grade: {score.grade}")
            details = score.details
            lines.append(f"    Success Rate: {details['success_rate']:.1f}%  "
                        f"Crashes: {details['total_crashes']}  "
                        f"(Severe: {details['severe_crashes']})  "
                        f"Avg Time: {details['avg_execution_time']:.4f}s")
            lines.append("")

        lines.append("-" * 80)
        lines.append("DETAILED TEST RESULTS")
        lines.append("-" * 80)
        lines.append("")

        for protocol, result in report.test_results.items():
            lines.append(f"Protocol: {protocol.upper()}")
            lines.append(f"  Total tests: {result.total_tests}")
            lines.append("")

            all_langs = set(result.successes.keys()) | set(result.failures.keys())
            for lang in sorted(all_langs):
                success = result.successes.get(lang, 0)
                failure = result.failures.get(lang, 0)
                rate = result.get_success_rate(lang)
                avg_time = result.get_avg_execution_time(lang)
                lines.append(f"  {lang.upper():10s}  "
                            f"Success: {success:5d}  "
                            f"Failure: {failure:5d}  "
                            f"Rate: {rate:6.2f}%  "
                            f"Avg Time: {avg_time:.4f}s")

                errors = result.error_types.get(lang, {})
                if errors:
                    error_str = ", ".join(f"{k}:{v}" for k, v in sorted(errors.items()))
                    lines.append(f"    Error types: {{{error_str}}}")
            lines.append("")

        lines.append("-" * 80)
        lines.append("CRASH SUMMARY")
        lines.append("-" * 80)
        lines.append("")

        crash_summary = ReportGenerator.generate_crash_summary(report)
        total_crashes = crash_summary["total_crashes"]

        if total_crashes == 0:
            lines.append("  No crashes detected! ✓")
        else:
            lines.append(f"  Total crashes: {total_crashes} (Severe: {crash_summary['severe_crashes']})")
            if crash_summary["by_protocol"]:
                lines.append(f"  By protocol: {dict(crash_summary['by_protocol'])}")
            if crash_summary["by_language"]:
                lines.append(f"  By language: {dict(crash_summary['by_language'])}")
            if crash_summary["by_error_type"]:
                lines.append(f"  By error type: {dict(crash_summary['by_error_type'])}")
            lines.append("")

            if total_crashes > max_crashes_display:
                lines.append(f"  Showing first {max_crashes_display} of {total_crashes} crashes")
                lines.append(f"  (Use --show-all-crashes to view all, or check JSON report)")
            lines.append("")

            lines.append("-" * 80)
            lines.append("CRASH DETAILS")
            lines.append("-" * 80)
            lines.append("")

            crash_count = 0
            for protocol, result in report.test_results.items():
                for i, crash in enumerate(result.crashes, 1):
                    if crash_count >= max_crashes_display:
                        break
                    crash_count += 1

                    lines.append(f"  [{crash_count}] {protocol.upper()} - {crash.language.upper()}")
                    lines.append(f"      Type:      {crash.error_type}")
                    lines.append(f"      Time:      {crash.timestamp}")
                    input_hex = crash.input_data.hex()
                    if len(input_hex) > 80:
                        input_hex = input_hex[:80] + "..."
                    lines.append(f"      Input hex: {input_hex}")
                    lines.append(f"      Input len: {len(crash.input_data)} bytes")

                    if show_stack and crash.crash_stack:
                        truncated_stack = ReportGenerator._truncate_stack(
                            crash.crash_stack,
                            max_lines=max_stack_lines,
                            max_chars_per_line=150
                        )
                        lines.append(f"      Stack:")
                        for stack_line in truncated_stack.splitlines():
                            lines.append(f"        {stack_line}")
                    lines.append("")

            if total_crashes > max_crashes_display:
                lines.append(f"  ... and {total_crashes - max_crashes_display} more crashes")
                lines.append(f"  Full details available in JSON report")

        return "\n".join(lines)

    @staticmethod
    def generate_json_report(report: RobustnessReport, output_path: str):
        report_dict = report.to_dict()
        report_dict["crash_summary"] = ReportGenerator.generate_crash_summary(report)
        with open(output_path, "w") as f:
            json.dump(report_dict, f, indent=2)

    @staticmethod
    def save_crash_inputs(report: RobustnessReport, output_dir: str, max_crashes: int = 1000):
        os.makedirs(output_dir, exist_ok=True)
        crash_count = 0
        for protocol, result in report.test_results.items():
            for i, crash in enumerate(result.crashes):
                if crash_count >= max_crashes:
                    break
                crash_count += 1
                safe_error_type = crash.error_type.replace("/", "_").replace("\\", "_")
                filename = f"crash_{protocol}_{crash.language}_{safe_error_type}_{crash_count}.bin"
                filepath = os.path.join(output_dir, filename)
                with open(filepath, "wb") as f:
                    f.write(crash.input_data)

        if crash_count >= max_crashes:
            with open(os.path.join(output_dir, "README.txt"), "w") as f:
                f.write(f"Note: Only first {max_crashes} crashes saved out of {sum(len(r.crashes) for r in report.test_results.values())} total.\n")
                f.write("Check JSON report for full crash list.\n")
