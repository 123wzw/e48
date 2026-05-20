import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .data_generator import FieldType
from .verifier import VerificationResult, VerificationStatus


class CompatibilityScore:
    PERFECT = 100.0
    MINOR_ISSUES = 90.0
    PRECISION_LOSS_THRESHOLD = 80.0
    SOME_ERRORS = 60.0
    MANY_ERRORS = 40.0
    CRITICAL = 0.0


@dataclass
class MatrixCell:
    source_lang: str
    target_lang: str
    field_type: str
    total_tests: int = 0
    matches: int = 0
    precision_losses: int = 0
    parse_errors: int = 0
    value_mismatches: int = 0
    type_mismatches: int = 0
    skipped: int = 0

    @property
    def compatibility_score(self) -> float:
        if self.total_tests == 0:
            return 0.0
        score = (self.matches / self.total_tests) * 100
        score -= (self.precision_losses / self.total_tests) * 10
        score -= (self.parse_errors / self.total_tests) * 50
        score -= (self.value_mismatches / self.total_tests) * 30
        score -= (self.type_mismatches / self.total_tests) * 40
        return max(0.0, min(100.0, score))

    @property
    def grade(self) -> str:
        score = self.compatibility_score
        if score >= 95:
            return "A+"
        elif score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "field_type": self.field_type,
            "field_type_desc": FieldType.get_description(self.field_type),
            "total_tests": self.total_tests,
            "matches": self.matches,
            "precision_losses": self.precision_losses,
            "parse_errors": self.parse_errors,
            "value_mismatches": self.value_mismatches,
            "type_mismatches": self.type_mismatches,
            "skipped": self.skipped,
            "compatibility_score": round(self.compatibility_score, 2),
            "grade": self.grade,
        }


@dataclass
class LanguagePairSummary:
    source_lang: str
    target_lang: str
    total_tests: int = 0
    matches: int = 0
    average_score: float = 0.0
    problematic_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "total_tests": self.total_tests,
            "matches": self.matches,
            "match_rate": round((self.matches / self.total_tests * 100) if self.total_tests > 0 else 0, 2),
            "average_score": round(self.average_score, 2),
            "problematic_fields": self.problematic_fields,
        }


class CompatibilityMatrix:
    def __init__(self, languages: List[str] = None, field_types: List[str] = None):
        self.languages = languages or ["python", "go", "java"]
        self.field_types = field_types or FieldType.ALL_TYPES
        self.cells: Dict[Tuple[str, str, str], MatrixCell] = {}
        self.verification_results: List[VerificationResult] = []

    def add_result(self, result: VerificationResult):
        self.verification_results.append(result)
        key = (result.source_language, result.target_language, result.field_type)
        if key not in self.cells:
            self.cells[key] = MatrixCell(
                source_lang=result.source_language,
                target_lang=result.target_language,
                field_type=result.field_type,
            )

        cell = self.cells[key]
        cell.total_tests += 1

        if result.status == VerificationStatus.MATCH:
            cell.matches += 1
        elif result.status == VerificationStatus.PRECISION_LOSS:
            cell.precision_losses += 1
        elif result.status == VerificationStatus.PARSE_ERROR:
            cell.parse_errors += 1
        elif result.status == VerificationStatus.VALUE_MISMATCH:
            cell.value_mismatches += 1
        elif result.status == VerificationStatus.TYPE_MISMATCH:
            cell.type_mismatches += 1
        elif result.status == VerificationStatus.SKIPPED:
            cell.skipped += 1

    def get_cell(self, source_lang: str, target_lang: str, field_type: str) -> Optional[MatrixCell]:
        return self.cells.get((source_lang, target_lang, field_type))

    def get_language_pair_summary(self, source_lang: str, target_lang: str) -> LanguagePairSummary:
        summary = LanguagePairSummary(source_lang=source_lang, target_lang=target_lang)
        scores = []
        problematic = []

        for field_type in self.field_types:
            cell = self.get_cell(source_lang, target_lang, field_type)
            if cell and cell.total_tests > 0:
                summary.total_tests += cell.total_tests
                summary.matches += cell.matches
                scores.append(cell.compatibility_score)
                if cell.compatibility_score < 80:
                    problematic.append(field_type)

        if scores:
            summary.average_score = sum(scores) / len(scores)
        summary.problematic_fields = problematic
        return summary

    def get_all_pair_summaries(self) -> List[LanguagePairSummary]:
        summaries = []
        for source in self.languages:
            for target in self.languages:
                if source != target:
                    summaries.append(self.get_language_pair_summary(source, target))
        return summaries

    def to_dict(self) -> Dict[str, Any]:
        return {
            "languages": self.languages,
            "field_types": [
                {"code": ft, "description": FieldType.get_description(ft)}
                for ft in self.field_types
            ],
            "cells": {
                f"{k[0]}->{k[1]}:{k[2]}": v.to_dict()
                for k, v in self.cells.items()
            },
            "language_pairs": [s.to_dict() for s in self.get_all_pair_summaries()],
        }


class MatrixRenderer:
    COLORS = {
        "A+": "\033[92m",
        "A": "\033[92m",
        "B": "\033[96m",
        "C": "\033[93m",
        "D": "\033[91m",
        "F": "\033[91m",
        "RESET": "\033[0m",
        "GREEN_BLOCK": "\033[48;5;22m",
        "YELLOW_BLOCK": "\033[48;5;94m",
        "RED_BLOCK": "\033[48;5;52m",
    }

    @staticmethod
    def get_color_for_score(score: float) -> str:
        if score >= 90:
            return MatrixRenderer.COLORS["GREEN_BLOCK"]
        elif score >= 70:
            return MatrixRenderer.COLORS["YELLOW_BLOCK"]
        else:
            return MatrixRenderer.COLORS["RED_BLOCK"]

    @staticmethod
    def render_heatmap(matrix: CompatibilityMatrix) -> str:
        lines = []
        lines.append("=" * 100)
        lines.append("跨语言兼容性矩阵热力图")
        lines.append("=" * 100)
        lines.append("")

        for source_lang in matrix.languages:
            for target_lang in matrix.languages:
                if source_lang == target_lang:
                    continue

                lines.append(f"  序列化: {source_lang.upper():8s}  →  反序列化: {target_lang.upper():8s}")
                lines.append("")

                header = f"  {'字段类型':18s} {'分数':>8s} {'等级':>6s} {'匹配':>6s} {'精度损失':>10s} {'解析错误':>10s} {'值不匹配':>10s}"
                lines.append(header)
                lines.append(f"  {'-' * 80}")

                total_score = 0
                field_count = 0

                for field_type in matrix.field_types:
                    cell = matrix.get_cell(source_lang, target_lang, field_type)
                    if not cell or cell.total_tests == 0:
                        continue

                    desc = FieldType.get_description(field_type)
                    score = cell.compatibility_score
                    color = MatrixRenderer.get_color_for_score(score)
                    reset = MatrixRenderer.COLORS["RESET"]

                    line = (
                        f"  {color}{desc:16s}{reset} "
                        f"{score:7.1f} "
                        f"{cell.grade:>5s} "
                        f"{cell.matches:>5d}/{cell.total_tests:<5d} "
                        f"{cell.precision_losses:>9d} "
                        f"{cell.parse_errors:>9d} "
                        f"{cell.value_mismatches:>9d}"
                    )
                    lines.append(line)

                    total_score += score
                    field_count += 1

                if field_count > 0:
                    avg_score = total_score / field_count
                    lines.append("")
                    lines.append(f"  平均兼容性分数: {avg_score:7.1f}")
                    lines.append("")

        return "\n".join(lines)

    @staticmethod
    def render_summary(matrix: CompatibilityMatrix) -> str:
        lines = []
        lines.append("=" * 80)
        lines.append("兼容性汇总")
        lines.append("=" * 80)
        lines.append("")

        pairs = matrix.get_all_pair_summaries()
        pairs.sort(key=lambda p: p.average_score, reverse=True)

        lines.append(f"  {'语言对':18s} {'平均分数':>10s} {'匹配率':>10s} {'问题字段':>20s}")
        lines.append(f"  {'-' * 70}")

        for pair in pairs:
            if pair.total_tests == 0:
                continue
            color = MatrixRenderer.get_color_for_score(pair.average_score)
            reset = MatrixRenderer.COLORS["RESET"]
            problem_count = len(pair.problematic_fields)
            problem_str = f"{problem_count} 个" if problem_count > 0 else "无"

            line = (
                f"  {color}{pair.source_lang.upper():>5s} → {pair.target_lang.upper():<5s}{reset}"
                f"{pair.average_score:>9.1f}  "
                f"{pair.match_rate:>8.1f}%  "
                f"{problem_str:>18s}"
            )
            lines.append(line)

            if pair.problematic_fields:
                fields_str = ", ".join(pair.problematic_fields[:5])
                if len(pair.problematic_fields) > 5:
                    fields_str += f"... (+{len(pair.problematic_fields) - 5})"
                lines.append(f"    问题字段: {fields_str}")

        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def render_detailed_issues(matrix: CompatibilityMatrix) -> str:
        lines = []
        lines.append("=" * 80)
        lines.append("详细问题分析")
        lines.append("=" * 80)
        lines.append("")

        issues_found = False
        for (source, target, field_type), cell in matrix.cells.items():
            if cell.compatibility_score < 90 and cell.total_tests > 0:
                issues_found = True
                lines.append(f"  {source.upper()} → {target.upper()} [{FieldType.get_description(field_type)}]")
                lines.append(f"    分数: {cell.compatibility_score:.1f} ({cell.grade})")

                if cell.parse_errors > 0:
                    lines.append(f"    ❌ 解析错误: {cell.parse_errors} 次")
                if cell.value_mismatches > 0:
                    lines.append(f"    ❌ 值不匹配: {cell.value_mismatches} 次")
                if cell.precision_losses > 0:
                    lines.append(f"    ⚠  精度损失: {cell.precision_losses} 次")
                if cell.type_mismatches > 0:
                    lines.append(f"    ❌ 类型不匹配: {cell.type_mismatches} 次")

                lines.append("")

        if not issues_found:
            lines.append("  ✓ 未发现明显兼容性问题!")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def generate_html_heatmap(matrix: CompatibilityMatrix, output_path: str):
        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>跨语言兼容性矩阵热力图</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        h1 {{ color: #333; text-align: center; }}
        h2 {{ color: #555; margin-top: 30px; }}
        .heatmap {{ border-collapse: collapse; margin: 20px auto; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .heatmap th, .heatmap td {{ padding: 12px; text-align: center; border: 1px solid #ddd; }}
        .heatmap th {{ background: #4CAF50; color: white; }}
        .score-excellent {{ background: #4CAF50; color: white; }}
        .score-good {{ background: #8BC34A; color: white; }}
        .score-moderate {{ background: #FFC107; color: #333; }}
        .score-poor {{ background: #FF9800; color: white; }}
        .score-bad {{ background: #f44336; color: white; }}
        .legend {{ display: flex; justify-content: center; gap: 10px; margin: 20px; }}
        .legend-item {{ padding: 5px 10px; border-radius: 4px; color: white; font-size: 12px; }}
        .pair-summary {{ background: white; padding: 20px; border-radius: 8px; margin: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        table.data {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        table.data th, table.data td {{ padding: 8px; text-align: left; border-bottom: 1px solid #ddd; }}
        table.data th {{ background: #f0f0f0; }}
        .issues {{ background: #ffebee; padding: 15px; border-radius: 4px; margin: 10px 0; }}
    </style>
</head>
<body>
    <h1>🔍 跨语言序列化协议兼容性矩阵</h1>

    <div class="legend">
        <div class="legend-item score-excellent">优秀 (≥90)</div>
        <div class="legend-item score-good">良好 (80-89)</div>
        <div class="legend-item score-moderate">一般 (70-79)</div>
        <div class="legend-item score-poor">较差 (60-69)</div>
        <div class="legend-item score-bad">很差 (<60)</div>
    </div>
"""

        for pair in matrix.get_all_pair_summaries():
            if pair.total_tests == 0:
                continue

            avg_score = pair.average_score
            score_class = "score-bad"
            if avg_score >= 90:
                score_class = "score-excellent"
            elif avg_score >= 80:
                score_class = "score-good"
            elif avg_score >= 70:
                score_class = "score-moderate"
            elif avg_score >= 60:
                score_class = "score-poor"

            html_content += f"""
    <div class="pair-summary">
        <h2>{pair.source_lang.upper()} → {pair.target_lang.upper()}</h2>
        <div style="font-size: 24px; font-weight: bold; margin: 10px 0;">
            平均分数: <span class="{score_class}" style="padding: 5px 15px; border-radius: 4px;">{avg_score:.1f}</span>
        </div>
        <p>匹配率: {pair.match_rate:.1f}% ({pair.matches}/{pair.total_tests})</p>

        <table class="data">
            <tr>
                <th>字段类型</th>
                <th>分数</th>
                <th>等级</th>
                <th>匹配/总数</th>
                <th>精度损失</th>
                <th>解析错误</th>
                <th>值不匹配</th>
            </tr>
"""

            for field_type in matrix.field_types:
                cell = matrix.get_cell(pair.source_lang, pair.target_lang, field_type)
                if not cell or cell.total_tests == 0:
                    continue

                field_score = cell.compatibility_score
                fscore_class = "score-bad"
                if field_score >= 90:
                    fscore_class = "score-excellent"
                elif field_score >= 80:
                    fscore_class = "score-good"
                elif field_score >= 70:
                    fscore_class = "score-moderate"
                elif field_score >= 60:
                    fscore_class = "score-poor"

                html_content += f"""
            <tr>
                <td>{FieldType.get_description(field_type)}</td>
                <td class="{fscore_class}">{field_score:.1f}</td>
                <td>{cell.grade}</td>
                <td>{cell.matches}/{cell.total_tests}</td>
                <td>{cell.precision_losses}</td>
                <td>{cell.parse_errors}</td>
                <td>{cell.value_mismatches}</td>
            </tr>
"""

            html_content += """
        </table>
    </div>
"""

        html_content += """
</body>
</html>
"""

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    @staticmethod
    def generate_json_report(matrix: CompatibilityMatrix, output_path: str):
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(matrix.to_dict(), f, indent=2, ensure_ascii=False)
