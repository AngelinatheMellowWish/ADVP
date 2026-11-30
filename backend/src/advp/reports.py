"""Markdown and HTML report generation from a completed pipeline run."""

from __future__ import annotations

import html
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from advp import __version__
from advp.config import get_settings
from advp.models import ChartSelection, Dataset, PipelineRun, PipelineStep

LANGUAGES = {"zh", "en"}
TEMPLATES = {"standard", "compact"}
MANIFEST_SCHEMA_VERSION = 1
CUSTOM_SECTION_FIELDS = {"key", "title", "body", "position", "include_charts"}
_MAX_CUSTOM_SECTIONS = 20
_MAX_CUSTOM_TITLE = 200
_MAX_CUSTOM_BODY = 50_000
_CUSTOM_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
DEFAULT_OUTLINE = [
    "overview",
    "quality",
    "analysis",
    "charts",
    "pipeline",
    "repro",
    "conclusion",
]
REPORT_SECTIONS = [*DEFAULT_OUTLINE, "appendix"]


@dataclass
class ReportChartImage:
    """One report chart capture attempt, successful or not."""

    selection_id: str | None
    chart_id: str | None
    image: Path | None
    note: str | None = None


def plan_chart_targets(directory: Path, run_id: str, count: int) -> list[Path]:
    """Return deterministic capture targets, keeping the legacy single-chart name."""
    if count == 1:
        return [directory / f"report_{run_id}_chart.png"]
    return [directory / f"report_{run_id}_chart_{index}.png" for index in range(1, count + 1)]


def _source_location(source_kind: str, options: dict[str, Any]) -> str | None:
    """Resolve a user-facing source location without leaking credentials."""
    if source_kind in {"web", "rendered_web"}:
        value = options.get("web_url")
    elif source_kind in {"websocket", "live"}:
        value = options.get("stream_url")
    elif source_kind == "remote":
        value = options.get("remote_label")
    elif source_kind == "s3":
        bucket = options.get("s3_bucket")
        key = options.get("s3_key")
        value = f"s3://{bucket}/{key}" if bucket and key else options.get("remote_label")
    elif source_kind == "sql":
        value = options.get("sql_label")
    elif source_kind == "kafka":
        value = options.get("kafka_topic") or options.get("stream_url")
    else:
        value = None
    return str(value) if value else None


def dataset_source_entry(dataset: Dataset, *, role: str) -> dict[str, Any]:
    """Describe one dataset for the report data-source appendix and manifest."""
    options = dataset.options or {}
    derived = bool(options.get("derived_from") or options.get("source_dataset_id"))
    source_kind = str(options.get("source_kind") or ("derived" if derived else "file"))
    mtime = None
    if dataset.source_mtime:
        mtime = datetime.fromtimestamp(float(dataset.source_mtime), UTC).isoformat()
    return {
        "dataset_id": dataset.id,
        "name": dataset.name,
        "role": role,
        "kind": dataset.kind,
        "format": dataset.format,
        "source_kind": source_kind,
        "location": _source_location(source_kind, options),
        "source_path": dataset.source_path,
        "sha256": dataset.source_sha256,
        "size_bytes": int(dataset.source_size or 0),
        "mtime": mtime,
        "row_count": int(dataset.row_count or 0),
        "sampled": bool(dataset.sampled),
        "derived_from": options.get("derived_from") or options.get("source_dataset_id"),
    }


def _format_bytes(value: int | None) -> str:
    size = float(value or 0)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{int(size)} B"


def _data_sources_lines(
    data_sources: list[dict[str, Any]] | None,
    text: dict[str, str],
) -> list[str]:
    """Render the data-source appendix table."""
    if not data_sources:
        return []
    roles = {
        "working": text["source_role_working"],
        "chart": text["source_role_chart"],
    }
    lines = [
        "",
        f"### {text['data_sources']}",
        "",
        f"| {text['source_dataset']} | {text['source_role']} | "
        f"{text['source_kind']} | {text['source_location']} | "
        f"{text['sha']} | {text['source_size']} |",
        "|---|---|---|---|---|---|",
    ]
    for item in data_sources:
        location = item.get("location") or item.get("source_path") or text["source_none"]
        lines.append(
            f"| {_md(str(item.get('name') or item.get('dataset_id') or ''))} | "
            f"{roles.get(str(item.get('role')), str(item.get('role') or ''))} | "
            f"`{_md(str(item.get('source_kind') or text['source_none']))}` | "
            f"`{_md(str(location))}` | "
            f"`{item.get('sha256') or ''}` | "
            f"{_format_bytes(item.get('size_bytes'))} |"
        )
    return lines


_REQUIREMENTS_PACKAGES = ("advp-backend", "polars", "pandas", "plotly", "numpy", "pyarrow")
TEXT: dict[str, dict[str, str]] = {
    "zh": {
        "title": "ADVP 分析报告",
        "dataset": "数据集",
        "generated": "生成时间",
        "app_version": "应用版本",
        "run": "管线运行",
        "source": "源数据集",
        "working": "工作数据集",
        "sha": "源 SHA-256",
        "text_stats_source": "文本统计抽取",
        "overview": "数据概览",
        "metric": "指标",
        "value": "值",
        "rows": "行数",
        "columns": "列数",
        "quality": "质量评分",
        "missing": "缺失单元",
        "sampled": "采样画像",
        "yes": "是",
        "no": "否",
        "quality_section": "数据质量",
        "issue_counts": "问题计数",
        "cleaning": "清洗",
        "analysis": "分析摘要",
        "no_analysis": "暂无分析摘要。",
        "summary": "摘要",
        "correlations": "相关列",
        "strength": "强度",
        "temporal": "时间列",
        "geo": "地理范围",
        "array": "数组",
        "chart": "图表选型",
        "chart_selection_ids": "报告图表清单",
        "no_selection": "暂无选型结果。",
        "fields": "字段",
        "aggregation": "聚合",
        "score": "评分",
        "confidence": "置信度",
        "reason": "理由",
        "style": "样式",
        "pipeline": "管线与成本",
        "step": "步骤",
        "status": "状态",
        "attempts": "尝试",
        "placeholder": "占位",
        "provider": "Provider",
        "tokens": "输入/输出 Token",
        "cost": "估算费用",
        "degraded": "降级",
        "conclusion": "结论",
        "default_conclusion": (
            "本报告由规则筛选与 AI 选型结果自动生成；请结合领域知识复核图表结论与数据限制。"
        ),
        "repro": "复现与限制",
        "selection_record": "选型记录",
        "figure_json": "图表 JSON",
        "report_formats": "报告同时提供 Markdown、HTML 与 PDF（PDF 由 HTML 打印）。",
        "sampling_note": "渲染使用 ADVP_RENDER_SAMPLE_ROWS（默认 20,000，上限 100,000）；"
        "分析使用 ADVP_ANALYSIS_SAMPLE_ROWS（默认 10,000，上限 100,000）；"
        "清洗最多使用 100,000 行预览。",
        "pricing_note": "模型与价格见选型记录与 Provider 配置；估算费用不代表供应商账单。",
        "appendix": "附录：追溯与血缘",
        "data_sources": "数据来源附录",
        "source_dataset": "数据集",
        "source_role": "角色",
        "source_kind": "来源类型",
        "source_location": "来源位置",
        "source_size": "大小",
        "source_role_working": "工作数据集",
        "source_role_chart": "图表数据集",
        "source_none": "—",
        "duration": "耗时",
        "retries": "重试",
        "error": "错误",
        "lineage": "数据血缘",
        "limitations": "限制：追溯来自本地运行记录；费用为估算值；日志不包含 API Key。",
        "chart_alt": "图表",
    },
    "en": {
        "title": "ADVP Analysis Report",
        "dataset": "Dataset",
        "generated": "Generated at",
        "app_version": "App version",
        "run": "Pipeline run",
        "source": "Source dataset",
        "working": "Working dataset",
        "sha": "Source SHA-256",
        "text_stats_source": "Text statistics extraction",
        "overview": "Data overview",
        "metric": "Metric",
        "value": "Value",
        "rows": "Rows",
        "columns": "Columns",
        "quality": "Quality score",
        "missing": "Missing cells",
        "sampled": "Sampled profile",
        "yes": "yes",
        "no": "no",
        "quality_section": "Data quality",
        "issue_counts": "Issue counts",
        "cleaning": "Cleaning",
        "analysis": "Analysis summary",
        "no_analysis": "No analysis summary.",
        "summary": "Summary",
        "correlations": "Correlations",
        "strength": "Strength",
        "temporal": "Temporal",
        "geo": "Geographic range",
        "array": "Array",
        "chart": "Chart selection",
        "chart_selection_ids": "Report chart list",
        "no_selection": "No selection result.",
        "fields": "Fields",
        "aggregation": "Aggregation",
        "score": "Score",
        "confidence": "Confidence",
        "reason": "Reason",
        "style": "Style",
        "pipeline": "Pipeline and cost",
        "step": "Step",
        "status": "Status",
        "attempts": "Attempts",
        "placeholder": "Placeholder",
        "provider": "Provider",
        "tokens": "Input/output tokens",
        "cost": "Estimated cost",
        "degraded": "Degraded",
        "conclusion": "Conclusion",
        "default_conclusion": "This report is generated from rule candidates and AI selection. "
        "Review the chart conclusions and data limitations with domain knowledge.",
        "repro": "Reproducibility and limitations",
        "selection_record": "Selection record",
        "figure_json": "Figure JSON",
        "report_formats": (
            "Reports are available as Markdown, HTML, and PDF (PDF printed from HTML)."
        ),
        "sampling_note": "Rendering uses ADVP_RENDER_SAMPLE_ROWS (default 20,000, max 100,000); "
        "analysis uses ADVP_ANALYSIS_SAMPLE_ROWS (default 10,000, max 100,000); "
        "cleaning uses at most 100,000 preview rows.",
        "pricing_note": "Models and prices come from the selection record and provider settings; "
        "estimated cost is not a provider invoice.",
        "appendix": "Appendix: traceability and lineage",
        "data_sources": "Data source appendix",
        "source_dataset": "Dataset",
        "source_role": "Role",
        "source_kind": "Source kind",
        "source_location": "Location",
        "source_size": "Size",
        "source_role_working": "Working dataset",
        "source_role_chart": "Chart dataset",
        "source_none": "—",
        "duration": "Duration",
        "retries": "Retries",
        "error": "Error",
        "lineage": "Lineage",
        "limitations": (
            "Limitations: trace data is local; cost is estimated; logs exclude API keys."
        ),
        "chart_alt": "Chart",
    },
}


def normalize_outline(outline: list[str] | None) -> list[str]:
    """Validate and return the ordered top-level report sections."""
    if outline is None:
        return list(DEFAULT_OUTLINE)
    ordered: list[str] = []
    for raw in outline:
        key = str(raw).strip()
        if key == "appendix":
            continue
        if key not in DEFAULT_OUTLINE:
            raise ValueError(f"unknown report section: {key}")
        if key in ordered:
            raise ValueError(f"duplicate report section: {key}")
        ordered.append(key)
    return ordered or list(DEFAULT_OUTLINE)


def normalize_custom_sections(
    custom_sections: list[dict[str, Any]] | None,
    *,
    section_count: int | None = None,
) -> list[dict[str, Any]]:
    """Validate custom report sections and return a normalized copy."""
    if custom_sections is None:
        return []
    if not isinstance(custom_sections, list):
        raise ValueError("custom_sections must be a list")
    if len(custom_sections) > _MAX_CUSTOM_SECTIONS:
        raise ValueError(f"at most {_MAX_CUSTOM_SECTIONS} custom sections are allowed")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in custom_sections:
        if not isinstance(raw, dict):
            raise ValueError("each custom section must be an object")
        unknown = sorted(set(raw) - CUSTOM_SECTION_FIELDS)
        if unknown:
            raise ValueError(f"unknown custom section field: {unknown[0]}")
        raw_key = raw.get("key")
        if not isinstance(raw_key, str):
            raise ValueError("custom section key is required")
        key = raw_key.strip()
        if not _CUSTOM_KEY_PATTERN.match(key):
            raise ValueError(f"invalid custom section key: {raw_key!r}")
        if key in REPORT_SECTIONS:
            raise ValueError(f"custom section key is reserved: {key}")
        if key in seen:
            raise ValueError(f"duplicate custom section key: {key}")
        title = raw.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("custom section title is required")
        title = title.strip()
        if len(title) > _MAX_CUSTOM_TITLE:
            raise ValueError(f"custom section title is too long: {key}")
        body = raw.get("body", "")
        if body is None:
            body = ""
        if not isinstance(body, str):
            raise ValueError(f"custom section body must be Markdown text: {key}")
        if len(body) > _MAX_CUSTOM_BODY:
            raise ValueError(f"custom section body is too long: {key}")
        position = raw.get("position")
        if isinstance(position, bool) or not isinstance(position, int):
            raise ValueError(f"custom section position must be an integer: {key}")
        if position < 0:
            raise ValueError(f"custom section position must be non-negative: {key}")
        include_charts = raw.get("include_charts", False)
        if not isinstance(include_charts, bool):
            raise ValueError(f"custom section include_charts must be a boolean: {key}")
        seen.add(key)
        normalized.append(
            {
                "key": key,
                "title": title,
                "body": body,
                "position": position,
                "include_charts": include_charts,
            }
        )
    if section_count is not None:
        for item in normalized:
            if int(item["position"]) > section_count:
                raise ValueError(f"custom section position is out of range: {item['key']}")
    return normalized


def report_directory(run: PipelineRun) -> Path:
    """Return the report output directory for a run."""
    directory = get_settings().workspace_dir / "exports" / run.project_id
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _effective_chart_images(
    selection: ChartSelection | None,
    *,
    chart_image: Path | None,
    chart_note: str | None,
    chart_images: list[ReportChartImage] | None,
) -> list[ReportChartImage]:
    if chart_images is not None:
        return chart_images
    if chart_image is None and not chart_note:
        return []
    return [
        ReportChartImage(
            selection_id=selection.id if selection else None,
            chart_id=selection.selected_chart_id if selection else None,
            image=chart_image,
            note=chart_note,
        )
    ]


def write_report_bundle(
    dataset: Dataset,
    run: PipelineRun,
    prior: dict[str, dict[str, Any]],
    selection: ChartSelection | None,
    steps: list[PipelineStep],
    *,
    language: str = "zh",
    template: str = "standard",
    conclusion: str | None = None,
    chart_image: Path | None = None,
    chart_note: str | None = None,
    chart_images: list[ReportChartImage] | None = None,
    outline: list[str] | None = None,
    chart_selections: list[ChartSelection] | None = None,
    custom_sections: list[dict[str, Any]] | None = None,
    chart_dataset_names: dict[str, str] | None = None,
    data_sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Write Markdown, HTML, and manifest files and return their paths and sizes."""
    normalized_outline = normalize_outline(outline)
    if data_sources is None:
        data_sources = [dataset_source_entry(dataset, role="working")]
    normalized_custom_sections = normalize_custom_sections(
        custom_sections,
        section_count=len(normalized_outline),
    )
    directory = report_directory(run)
    effective_selections = (
        chart_selections if chart_selections is not None else ([selection] if selection else [])
    )
    effective_chart_images = _effective_chart_images(
        selection,
        chart_image=chart_image,
        chart_note=chart_note,
        chart_images=chart_images,
    )
    markdown = build_report(
        dataset,
        run,
        prior,
        selection,
        steps,
        language=language,
        template=template,
        conclusion=conclusion,
        chart_images=effective_chart_images,
        outline=normalized_outline,
        chart_selections=effective_selections,
        custom_sections=normalized_custom_sections,
        data_sources=data_sources,
    )
    md_path = directory / f"report_{run.id}.md"
    html_path = directory / f"report_{run.id}.html"
    md_path.write_text(markdown, encoding="utf-8")
    html_path.write_text(build_report_html(markdown, language=language), encoding="utf-8")
    result = (selection.result_json or {}) if selection else {}
    selected = result.get("selected") or {}
    chart_entries = [
        {
            "selection_id": item.selection_id,
            "chart_id": item.chart_id,
            "file": item.image.name if item.image else None,
            "captured": item.image is not None,
            "note": item.note,
        }
        for item in effective_chart_images
    ]
    chart_files = [str(item["file"]) for item in chart_entries if item["file"]]
    manifest = {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "app_version": __version__,
        "generated_at": datetime.now(UTC).isoformat(),
        "run_id": run.id,
        "project_id": run.project_id,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "source_sha256": dataset.source_sha256,
        "chart_id": selected.get("chart_id")
        or (selection.selected_chart_id if selection else None),
        "provider_name": selection.provider_name if selection else None,
        "model": selection.model if selection else None,
        "prompt_version": selection.prompt_version if selection else None,
        "language": language,
        "template": template,
        "outline": normalized_outline,
        "custom_sections": normalized_custom_sections,
        "chart_selection_ids": [item.id for item in effective_selections],
        "chart_lineage": [
            _chart_lineage(item, chart_dataset_names) for item in effective_selections
        ],
        "data_sources": data_sources,
        "charts": chart_entries,
        "custom_conclusion": bool(conclusion and conclusion.strip()),
        "parameters": {
            "report_language": language,
            "report_template": template,
            "report_outline": normalized_outline,
            "report_custom_sections": normalized_custom_sections,
            "report_include_chart": bool(chart_files),
            "report_chart_count": len(chart_entries),
            "report_chart_selection_ids": [item.id for item in effective_selections],
        },
        "files": {
            "markdown": md_path.name,
            "html": html_path.name,
            "chart": chart_files[0] if chart_files else None,
            "charts": chart_files,
        },
        "trace_url": f"/api/pipeline-runs/{run.id}/trace",
    }
    manifest_path = directory / f"manifest_{run.id}.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    chart_paths = [str(item.image) for item in effective_chart_images if item.image is not None]
    return {
        "directory": str(directory),
        "md_path": str(md_path),
        "html_path": str(html_path),
        "manifest_path": str(manifest_path),
        "chart_path": chart_paths[0] if chart_paths else None,
        "chart_paths": chart_paths,
        "bytes": md_path.stat().st_size,
        "html_bytes": html_path.stat().st_size,
        "language": language,
        "template": template,
        "manifest": manifest,
    }


def write_report(
    dataset: Dataset,
    run: PipelineRun,
    prior: dict[str, dict[str, Any]],
    selection: ChartSelection | None,
    steps: list[PipelineStep],
    **kwargs: Any,
) -> Path:
    """Write a Markdown report into the workspace and return its path."""
    return Path(write_report_bundle(dataset, run, prior, selection, steps, **kwargs)["md_path"])


def build_reproducible_package(
    session: Session,
    run: PipelineRun,
    *,
    include_derived: bool = False,
    outline: list[str] | None = None,
) -> dict[str, Any]:
    """Write a reproducible zip with script, notebook, manifest, and data hashes."""
    normalized_outline = normalize_outline(outline)
    steps = list(
        session.scalars(
            select(PipelineStep)
            .where(PipelineStep.run_id == run.id)
            .order_by(PipelineStep.position)
        ).all()
    )
    working_id = str(run.options.get("working_dataset_id") or run.dataset_id)
    dataset = session.get(Dataset, working_id)
    if dataset is None:
        raise ValueError("working dataset was not found")
    selection_id = next(
        (
            (step.output_json or {}).get("selection_id")
            for step in steps
            if step.key == "selection" and step.status == "succeeded"
        ),
        None,
    )
    selection = session.get(ChartSelection, str(selection_id)) if selection_id else None
    prior = {step.key: step.output_json for step in steps if step.status == "succeeded"}
    language = str(run.options.get("report_language") or "zh")
    template = str(run.options.get("report_template") or "standard")
    stored_custom = run.options.get("custom_sections")
    if not isinstance(stored_custom, list):
        stored_custom = run.options.get("report_custom_sections")
    normalized_custom_sections = normalize_custom_sections(
        stored_custom if isinstance(stored_custom, list) else None,
        section_count=len(normalized_outline),
    )
    directory = report_directory(run)
    script = _build_run_script(dataset, run, selection, normalized_outline)
    notebook = _build_notebook(script)
    report_step = next((step for step in steps if step.key == "report"), None)
    report_output = (report_step.output_json or {}) if report_step is not None else {}
    report_path = Path(str(report_output.get("path") or ""))
    if report_path.is_file():
        report_markdown = report_path.read_text(encoding="utf-8")
    else:
        report_markdown = build_report(
            dataset,
            run,
            prior,
            selection,
            steps,
            language=language,
            template=template,
            outline=normalized_outline,
            custom_sections=normalized_custom_sections,
        )
    files: dict[str, str | bytes] = {
        "run.py": script,
        "report.ipynb": json.dumps(notebook, ensure_ascii=False, indent=2),
        "requirements.lock": _requirements_lock(),
        "data.json": json.dumps(
            _package_data(dataset, run, include_derived=include_derived),
            ensure_ascii=False,
            indent=2,
        ),
        "report.md": report_markdown,
    }
    if selection is not None:
        files["chart.json"] = json.dumps(selection.result_json or {}, ensure_ascii=False, indent=2)
    derived_files: list[str] = []
    if include_derived:
        derived = _derived_payload(dataset)
        for name, content in derived.items():
            files[name] = content
            derived_files.append(name)
    manifest = {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "app_version": __version__,
        "generated_at": datetime.now(UTC).isoformat(),
        "run_id": run.id,
        "project_id": run.project_id,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "source_sha256": dataset.source_sha256,
        "selection_id": selection.id if selection is not None else None,
        "chart_id": (selection.selected_chart_id if selection is not None else None),
        "language": language,
        "template": template,
        "outline": normalized_outline,
        "custom_sections": normalized_custom_sections,
        "includes_raw_data": False,
        "includes_derived": include_derived,
        "files": sorted([*files, "manifest.json"]),
        "derived_files": sorted(derived_files),
        "privacy": (
            "Raw source data is never copied into this package. Derived files and "
            "preview samples are included only when explicitly requested."
        ),
    }
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2)
    zip_path = directory / f"repro_{run.id}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in files.items():
            data = payload.encode("utf-8") if isinstance(payload, str) else payload
            archive.writestr(name, data)
    return {
        "path": str(zip_path),
        "filename": zip_path.name,
        "bytes": zip_path.stat().st_size,
        "manifest": manifest,
    }


def _build_run_script(
    dataset: Dataset,
    run: PipelineRun,
    selection: ChartSelection | None,
    outline: list[str],
) -> str:
    config = {
        "run_id": run.id,
        "project_id": run.project_id,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "source_format": dataset.format,
        "source_sha256": dataset.source_sha256,
        "chart_id": selection.selected_chart_id if selection is not None else None,
        "selection": (selection.result_json or {}).get("selected")
        if selection is not None
        else None,
        "outline": outline,
    }
    return (
        '"""ADVP reproducible run.\n\n'
        "Generated by ADVP. The original source file is not embedded; verify the\n"
        "SHA-256 in data.json before rerunning against your local copy.\n"
        '"""\n\n'
        "from __future__ import annotations\n\n"
        "import json\n"
        "from pathlib import Path\n\n"
        f"RUN = json.loads(r'''{json.dumps(config, ensure_ascii=False, indent=2)}''')\n"
        "DATA = json.loads(Path('data.json').read_text(encoding='utf-8'))\n\n\n"
        "def main() -> None:\n"
        "    print(f\"ADVP run {RUN['run_id']} on {RUN['dataset_name']}\")\n"
        "    print(f\"Source SHA-256: {RUN['source_sha256']}\")\n"
        "    print(f\"Chart: {RUN['chart_id'] or 'rule fallback'}\")\n"
        "    print('Load the source file from DATA[\"source_path\"] with pandas or polars,')\n"
        "    print('then apply the chart configuration in chart.json.')\n\n\n"
        "if __name__ == '__main__':\n"
        "    main()\n"
    )


def _build_notebook(script: str) -> dict[str, Any]:
    return {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": script.splitlines(keepends=True),
            }
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def _requirements_lock() -> str:
    lines = ["# ADVP reproducible package; versions captured on export."]
    for name in _REQUIREMENTS_PACKAGES:
        try:
            version = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
        lines.append(f"{name}=={version}")
    return "\n".join(lines) + "\n"


def _package_data(dataset: Dataset, run: PipelineRun, *, include_derived: bool) -> dict[str, Any]:
    return {
        "run_id": run.id,
        "project_id": run.project_id,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "kind": dataset.kind,
        "format": dataset.format,
        "source_path": dataset.source_path,
        "source_sha256": dataset.source_sha256,
        "source_size": dataset.source_size,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "sampled": dataset.sampled,
        "options": dataset.options,
        "includes_derived_copy": include_derived,
        "raw_data_embedded": False,
    }


def _derived_payload(dataset: Dataset) -> dict[str, bytes]:
    settings = get_settings()
    payload: dict[str, bytes] = {}
    source = Path(dataset.source_path)
    try:
        source.resolve().relative_to(settings.workspace_dir.resolve())
    except (OSError, ValueError):
        source = Path()
    if source.is_file():
        payload[f"derived/{source.name}"] = source.read_bytes()
    rows = list(dataset.preview_json or [])
    if rows:
        payload["samples/preview.json"] = json.dumps(rows, ensure_ascii=False, indent=2).encode(
            "utf-8"
        )
    return payload


def _chart_lineage(
    selection: ChartSelection,
    dataset_names: dict[str, str] | None = None,
) -> dict[str, Any]:
    result = selection.result_json or {}
    selected = result.get("selected") or {}
    return {
        "selection_id": selection.id,
        "dataset_id": selection.dataset_id,
        "dataset_name": (dataset_names or {}).get(selection.dataset_id),
        "chart_id": selected.get("chart_id") or selection.selected_chart_id,
        "parent_selection_id": selection.parent_selection_id,
        "source": selection.source,
    }


def build_report(
    dataset: Dataset,
    run: PipelineRun,
    prior: dict[str, dict[str, Any]],
    selection: ChartSelection | None,
    steps: list[PipelineStep],
    *,
    language: str = "zh",
    template: str = "standard",
    conclusion: str | None = None,
    chart_image: str | None = None,
    chart_note: str | None = None,
    chart_images: list[ReportChartImage] | None = None,
    outline: list[str] | None = None,
    chart_selections: list[ChartSelection] | None = None,
    custom_sections: list[dict[str, Any]] | None = None,
    data_sources: list[dict[str, Any]] | None = None,
) -> str:
    """Build a Markdown report with profile, analysis, selection, and lineage."""
    if data_sources is None:
        data_sources = [dataset_source_entry(dataset, role="working")]
    if chart_images is None:
        chart_images = []
        if chart_image or chart_note:
            chart_images.append(
                ReportChartImage(
                    selection_id=selection.id if selection else None,
                    chart_id=selection.selected_chart_id if selection else None,
                    image=Path(chart_image) if chart_image else None,
                    note=chart_note,
                )
            )
    normalized_outline = normalize_outline(outline)
    normalized_custom_sections = normalize_custom_sections(
        custom_sections,
        section_count=len(normalized_outline),
    )
    lang = language if language in LANGUAGES else "zh"
    mode = template if template in TEMPLATES else "standard"
    text = TEXT[lang]
    profile = prior.get("profile") or {}
    analysis = prior.get("analyze", {}).get("analysis") or {}
    result = (selection.result_json or {}) if selection else {}
    selected = result.get("selected")
    top3 = result.get("top3") or []
    lines: list[str] = [
        f"# {text['title']}",
        "",
        f"- {text['dataset']}：{_md(dataset.name)}",
        f"- {text['generated']}：{datetime.now(UTC).isoformat()}",
        f"- {text['app_version']}：{__version__}",
        f"- {text['run']}：`{run.id}`",
        f"- {text['source']}：`{run.dataset_id}`",
        f"- {text['working']}：`{dataset.id}`",
        f"- {text['sha']}：`{dataset.source_sha256}`",
    ]
    source_kind = (dataset.options or {}).get("source_kind")
    if source_kind == "text_stats":
        stats = (dataset.options or {}).get("text_stats") or {}
        if lang == "zh":
            method = "AI 增强" if stats.get("ai_used") else "本地规则"
            lines.append(
                f"- {text['text_stats_source']}：{stats.get('shape', 'long')}表 / "
                f"{method}；导入前须人工确认，原文件不复制。"
            )
        else:
            method = "AI-enhanced" if stats.get("ai_used") else "rule-based"
            lines.append(
                f"- {text['text_stats_source']}：{stats.get('shape', 'long')} table / "
                f"{method}; manual confirmation is required and the source file is not copied."
            )
    lines.extend(
        [
            "",
            f"## 1. {text['overview']}",
            "",
            f"| {text['metric']} | {text['value']} |",
            "|---|---|",
            f"| {text['rows']} | {profile.get('row_count', dataset.row_count)} |",
            f"| {text['columns']} | {profile.get('column_count', dataset.column_count)} |",
            f"| {text['quality']} | {profile.get('quality_score', '—')} |",
            f"| {text['missing']} | {profile.get('missing_cells', '—')} |",
            f"| {text['sampled']} | "
            f"{text['yes'] if profile.get('sampled', dataset.sampled) else text['no']} |",
            "",
            f"## 2. {text['quality_section']}",
            "",
            f"- {text['issue_counts']}：`{profile.get('issue_counts') or {}}`",
            f"- {text['cleaning']}：`{prior.get('clean') or {'skipped': True}}`",
            "",
            f"## 3. {text['analysis']}",
            "",
        ]
    )
    lines.extend(_analysis_lines(analysis, lang, text))
    lines.extend(["", f"## 4. {text['chart']}", ""])
    multiple = len(chart_images) > 1
    for index, item in enumerate(chart_images, start=1):
        alt = f"{text['chart_alt']} {index}" if multiple else text["chart_alt"]
        if item.image is not None:
            lines.extend([f"![{alt}]({item.image.name})", ""])
            if multiple:
                label = item.chart_id or item.selection_id or str(index)
                detail = f"{label} · `{item.selection_id}`" if item.selection_id else label
                lines.extend([f"- {alt}：{_md(detail)}", ""])
            continue
        note = item.note or "—"
        lines.append(f"- {alt}：未嵌入（{_md(note)}）")
        if item.selection_id:
            lines.append(
                f"- {text['figure_json']}：`/api/chart-selections/{item.selection_id}/figure`"
            )
        lines.append("")
    lines.extend(_selection_lines(selected, top3, lang, text, compact=mode == "compact"))
    ordered = (
        chart_selections if chart_selections is not None else ([selection] if selection else [])
    )
    if ordered:
        lines.extend(
            [
                "",
                f"- {text['chart_selection_ids']}："
                + ", ".join(f"`{item.id}`" for item in ordered),
            ]
        )
    lines.extend(
        [
            "",
            f"## 5. {text['pipeline']}",
            "",
            f"| {text['step']} | {text['status']} | {text['attempts']} | {text['placeholder']} |",
            "|---|---|---:|---|",
        ]
    )
    for step in steps:
        lines.append(
            f"| {_md(step.name)} | {step.status} | {step.attempts} | "
            f"{text['yes'] if step.placeholder else text['no']} |"
        )
    usage = prior.get("selection", {}).get("usage") or {}
    lines.extend(
        [
            "",
            f"- {text['provider']}：`{prior.get('selection', {}).get('provider_name') or '—'}`",
            f"- {text['tokens']}：{usage.get('input_tokens', 0)} / {usage.get('output_tokens', 0)}",
            f"- {text['cost']}：{usage.get('estimated_cost', 0)} {usage.get('currency', 'USD')}",
            f"- {text['degraded']}："
            f"{text['yes'] if prior.get('selection', {}).get('degraded') else text['no']}",
            "",
            f"## 6. {text['repro']}",
            "",
            f"- {text['selection_record']}：`{selection.id if selection else '—'}`",
            f"- {text['figure_json']}：`GET /api/chart-selections/"
            f"{selection.id if selection else '—'}/figure`",
            f"- {text['report_formats']}",
            f"- {text['sampling_note']}",
            f"- {text['pricing_note']}",
            f"- {text['limitations']}",
            "",
        ]
    )
    lines.extend(_data_sources_lines(data_sources, text))
    if mode == "standard":
        lines.extend(_trace_appendix(steps, selection, text))
    lines.extend(["", f"## 7. {text['conclusion']}", ""])
    lines.append(
        conclusion.strip() if conclusion and conclusion.strip() else text["default_conclusion"]
    )
    lines.append("")
    if normalized_outline != DEFAULT_OUTLINE:
        lines = _reorder_sections(lines, normalized_outline)
    lines = _insert_custom_sections(lines, normalized_custom_sections, text, ordered)
    return "\n".join(lines)


def _insert_custom_sections(
    lines: list[str],
    custom_sections: list[dict[str, Any]],
    text: dict[str, str],
    selections: list[ChartSelection],
) -> list[str]:
    """Insert custom Markdown sections at their requested positions."""
    if not custom_sections:
        return lines
    preamble: list[str] = []
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in lines:
        if line.startswith("## ") and not re.match(r"^## \d+\.\d+ ", line):
            current = [line]
            blocks.append(current)
        elif current is None:
            preamble.append(line)
        else:
            current.append(line)
    inserted: list[dict[str, Any]] = []
    for item in sorted(custom_sections, key=lambda entry: int(entry["position"])):
        position = int(item["position"])
        shift = sum(1 for prior in inserted if int(prior["position"]) <= position)
        index = min(position + shift, len(blocks))
        blocks.insert(index, _custom_section_block(item, text, selections))
        inserted.append(item)
    return [*preamble, *(line for block in blocks for line in block)]


def _custom_section_block(
    item: dict[str, Any],
    text: dict[str, str],
    selections: list[ChartSelection],
) -> list[str]:
    lines = ["", f"## {_md(str(item['title']))}", ""]
    body = str(item.get("body") or "").strip()
    if body:
        lines.extend(body.splitlines())
        lines.append("")
    if item.get("include_charts") and selections:
        lines.append(
            f"- {text['chart_selection_ids']}："
            + ", ".join(f"`{selection.id}`" for selection in selections)
        )
        lines.append("")
    return lines


def _reorder_sections(lines: list[str], outline: list[str]) -> list[str]:
    """Reorder and renumber top-level ``##`` sections by outline keys."""
    preamble: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    section_index = 0
    for line in lines:
        if line.startswith("## ") and not line.startswith("## 6.1 "):
            if section_index < len(DEFAULT_OUTLINE):
                current = DEFAULT_OUTLINE[section_index]
                sections.setdefault(current, []).append(line)
                section_index += 1
            else:
                current = None
                preamble.append(line)
            continue
        if current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
    rebuilt = list(preamble)
    for index, key in enumerate(outline, start=1):
        section = sections.get(key)
        if not section:
            continue
        heading, *body = section
        title = heading.split(". ", 1)[-1] if ". " in heading else heading[3:]
        rebuilt.append(f"## {index}. {title}")
        rebuilt.extend(
            re.sub(r"^## 6\.1 ", f"## {index}.1 ", line) if line.startswith("## 6.1 ") else line
            for line in body
        )
    return rebuilt


_DOCX_INLINE_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def _add_docx_inline(paragraph: Any, text: str) -> None:
    for part in _DOCX_INLINE_RE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
        elif part.startswith("[") and "](" in part:
            run = paragraph.add_run(part[1 : part.index("]")])
        else:
            paragraph.add_run(part)


def _docx_table(document: Any, lines: list[str]) -> None:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in lines
        if not re.fullmatch(r"\|?[\s:|-]+\|?", line.strip())
    ]
    if not rows:
        return
    width = max(len(row) for row in rows)
    table = document.add_table(rows=0, cols=width)
    table.style = "Table Grid"
    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for index in range(width):
            text = row[index] if index < len(row) else ""
            cells[index].text = ""
            paragraph = cells[index].paragraphs[0]
            _add_docx_inline(paragraph, text)
            if row_index == 0:
                for run in paragraph.runs:
                    run.bold = True


def build_report_docx(
    markdown: str,
    report_dir: Path,
    output_path: Path,
) -> Path:
    """Convert the Markdown report into a Word document with tables and charts."""
    from docx import Document
    from docx.shared import Inches

    document = Document()
    buffer: list[str] = []

    def flush() -> None:
        if not buffer:
            return
        paragraph = document.add_paragraph()
        _add_docx_inline(paragraph, " ".join(buffer).strip())
        buffer.clear()

    lines = markdown.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            index += 1
            code: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            paragraph = document.add_paragraph()
            run = paragraph.add_run("\n".join(code))
            run.font.name = "Consolas"
            index += 1
            continue
        if not stripped:
            flush()
            index += 1
            continue
        if stripped.startswith("#"):
            flush()
            level = len(stripped) - len(stripped.lstrip("#"))
            document.add_heading(stripped[level:].strip(), level=min(level, 4))
            index += 1
            continue
        if stripped in {"---", "***"}:
            flush()
            index += 1
            continue
        image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if image:
            flush()
            target = report_dir / image.group(2)
            if target.is_file():
                document.add_picture(str(target), width=Inches(6.0))
            else:
                document.add_paragraph(image.group(1))
            index += 1
            continue
        if stripped.startswith("|") and index + 1 < len(lines):
            table_lines = [stripped]
            cursor = index + 1
            while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                table_lines.append(lines[cursor].strip())
                cursor += 1
            if len(table_lines) >= 2 and re.fullmatch(r"\|?[\s:|-]+\|?", table_lines[1]):
                flush()
                _docx_table(document, table_lines)
                index = cursor
                continue
        if stripped.startswith(("- ", "* ")):
            flush()
            document.add_paragraph(stripped[2:].strip(), style="List Bullet")
            index += 1
            continue
        if re.match(r"^\d+\.\s", stripped):
            flush()
            document.add_paragraph(
                re.sub(r"^\d+\.\s", "", stripped),
                style="List Number",
            )
            index += 1
            continue
        buffer.append(stripped)
        index += 1
    flush()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output_path))
    return output_path


def build_report_html(markdown: str, *, language: str = "zh") -> str:
    """Render the controlled report Markdown as a standalone HTML document."""
    lang = language if language in LANGUAGES else "zh"
    body = _markdown_to_html(markdown)
    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>ADVP Report</title>
  <style>
    body {{ margin: 0; background: #f7f9fc; color: #142033;
      font-family: "Segoe UI", "Microsoft YaHei", sans-serif; }}
    main {{ max-width: 980px; margin: 0 auto; padding: 32px 40px 64px; background: #ffffff; }}
    h1 {{ font-size: 28px; margin: 0 0 16px; }}
    h2 {{ font-size: 20px; margin-top: 28px; border-bottom: 1px solid #dce5f0;
      padding-bottom: 6px; }}
    h3 {{ font-size: 16px; margin-top: 20px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 13px; }}
    th, td {{ border: 1px solid #dce5f0; padding: 6px 8px; text-align: left; vertical-align: top; }}
    th {{ background: #eef4fb; }}
    code {{ background: #eef2f7; padding: 1px 4px; border-radius: 4px; font-size: 12px; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 12px;
      border-radius: 8px; overflow: auto; }}
    figure {{ margin: 16px 0; }}
    img {{ max-width: 100%; border: 1px solid #dce5f0; border-radius: 8px; }}
    ul, ol {{ padding-left: 22px; }}
    li {{ margin: 4px 0; }}
    @media print {{ main {{ max-width: none; padding: 0; }} body {{ background: #ffffff; }} }}
  </style>
</head>
<body><main>
{body}
</main></body>
</html>
"""


def _analysis_lines(
    analysis: dict[str, Any],
    lang: str,
    text: dict[str, str],
) -> list[str]:
    if not analysis:
        return [text["no_analysis"]]
    lines = [f"- {text['summary']}：{analysis.get('summary', '—')}", ""]
    correlations = analysis.get("correlations") or []
    if correlations:
        lines.extend([f"| {text['correlations']} | r | {text['strength']} |", "|---|---:|---|"])
        for item in correlations:
            lines.append(
                f"| {_md(str(item.get('left')))} × {_md(str(item.get('right')))} | "
                f"{item.get('r')} | {item.get('strength')} |"
            )
        lines.append("")
    for item in analysis.get("temporal") or []:
        lines.append(
            f"- {text['temporal']} {_md(str(item.get('name')))}：{item.get('start')} → "
            f"{item.get('end')}，max gap {item.get('max_gap_seconds')} s"
        )
    if analysis.get("geo"):
        lines.append(f"- {text['geo']}：`{analysis['geo']}`")
    if analysis.get("array"):
        lines.append(f"- {text['array']}：`{analysis['array']}`")
    return lines


def _selection_lines(
    selected: dict[str, Any] | None,
    top3: list[dict[str, Any]],
    lang: str,
    text: dict[str, str],
    *,
    compact: bool,
) -> list[str]:
    if not selected:
        return [text["no_selection"]]
    name = selected.get("name") or {}
    chart_name = name.get(lang) or name.get("zh") or selected.get("chart_id")
    lines = [
        f"- {text['chart']}：**{_md(str(chart_name))}** (`{selected.get('chart_id')}`)",
        f"- {text['fields']}：`{selected.get('fields')}`",
        f"- {text['aggregation']}：`{selected.get('aggregation')}`",
        f"- {text['score']}：{selected.get('score')} · "
        f"{text['confidence']}：{selected.get('confidence')}",
        f"- {text['reason']}：{_md(str(selected.get('reason')))}",
    ]
    if selected.get("style"):
        lines.append(f"- {text['style']}：`{selected.get('style')}`")
    if top3 and not compact:
        lines.extend(["", "### Top3", ""])
        for index, item in enumerate(top3, start=1):
            item_name = item.get("name") or {}
            label = item_name.get(lang) or item_name.get("zh") or item.get("chart_id")
            lines.append(
                f"{index}. {_md(str(label))} · {item.get('score')} — {_md(str(item.get('reason')))}"
            )
    return lines


def _trace_appendix(
    steps: list[PipelineStep],
    selection: ChartSelection | None,
    text: dict[str, str],
) -> list[str]:
    lines = ["", f"## 6.1 {text['appendix']}", ""]
    lines.extend(
        [
            f"| {text['step']} | {text['status']} | {text['duration']} | "
            f"{text['attempts']} | {text['error']} |",
            "|---|---|---:|---:|---|",
        ]
    )
    for step in steps:
        duration = 0
        if step.started_at is not None and step.finished_at is not None:
            duration = max(
                0,
                int((_aware(step.finished_at) - _aware(step.started_at)).total_seconds() * 1000),
            )
        lines.append(
            f"| {_md(step.name)} | {step.status} | {duration} ms | {step.attempts} | "
            f"{_md(step.error or '')} |"
        )
    lines.extend(["", f"- {text['lineage']}：`{selection.id if selection else '—'}`"])
    lines.append(f"- {text['limitations']}")
    return lines


def _markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith("```"):
            index += 1
            block: list[str] = []
            while index < len(lines) and not lines[index].startswith("```"):
                block.append(lines[index])
                index += 1
            index += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(block))}</code></pre>")
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            index += 1
            continue
        image = re.match(r"^!\[(.*?)\]\((.*?)\)$", line.strip())
        if image:
            alt = html.escape(image.group(1))
            src = html.escape(image.group(2), quote=True)
            out.append(f'<figure><img src="{src}" alt="{alt}" /></figure>')
            index += 1
            continue
        if line.lstrip().startswith("|"):
            table_lines: list[str] = []
            while index < len(lines) and lines[index].lstrip().startswith("|"):
                table_lines.append(lines[index].strip())
                index += 1
            out.append(_table_html(table_lines))
            continue
        if re.match(r"^\s*[-*]\s+", line):
            items: list[str] = []
            while index < len(lines) and re.match(r"^\s*[-*]\s+", lines[index]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[index]))
                index += 1
            out.append("<ul>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ul>")
            continue
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while index < len(lines) and re.match(r"^\s*\d+\.\s+", lines[index]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[index]))
                index += 1
            out.append("<ol>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ol>")
            continue
        paragraph: list[str] = []
        while index < len(lines) and lines[index].strip():
            if lines[index].startswith("#") or lines[index].startswith("```"):
                break
            if lines[index].lstrip().startswith("|") or re.match(r"^\s*[-*]\s+", lines[index]):
                break
            if re.match(r"^\s*\d+\.\s+", lines[index]):
                break
            paragraph.append(lines[index].strip())
            index += 1
        if paragraph:
            out.append(f"<p>{_inline(' '.join(paragraph))}</p>")
    return "\n".join(out)


def _table_html(lines: list[str]) -> str:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in lines
        if not re.match(r"^\|?[\s:|-]+\|?$", line.strip())
    ]
    if not rows:
        return ""
    header, *body = rows
    head = "".join(f"<th>{_inline(cell)}</th>" for cell in header)
    body_html = "".join(
        "<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>" for row in body
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body_html}</tbody></table>"


def _inline(value: str) -> str:
    escaped = html.escape(value)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)
    return re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', escaped)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def export_filename(
    dataset: Dataset,
    selection: ChartSelection | None,
    extension: str,
) -> str:
    """Build a safe export name with dataset, chart, version, and timestamp."""
    chart = selection.selected_chart_id if selection is not None else "report"
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    raw = f"ADVP_{dataset.name}_{chart}_v{__version__}_{stamp}.{extension}"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", raw)


def _md(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
