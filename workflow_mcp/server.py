"""workflow-mcp：把 workflow-templates 仓库中的 AI 工作流模板暴露为 MCP 工具。

工具（Tools）：
    list_templates       列出仓库内所有可用模板
    get_template_info    查看模板的输入-处理-输出契约（JSON Schema + DAG 概要）
    run_template         执行指定模板（输入 JSON，返回结构化数据 + 报告文本）

运行：
    python -m workflow_mcp.server                 # stdio（默认）
    python -m workflow_mcp.server --transport streamable-http
"""

from __future__ import annotations

import argparse
import json

from fastmcp import FastMCP

from .runner import run_template as _run_template
from .templates_registry import get_template, list_templates as _list, template_dir

mcp = FastMCP(
    "workflow-mcp",
    version="0.1.0",
    instructions="把 workflow-templates 仓库中的 AI 工作流模板暴露为可调用工具：列出模板、查看输入/输出契约、执行模板产出结构化结果。",
)


@mcp.tool()
def list_templates() -> list[dict]:
    """列出 workflow-templates 仓库中所有可用的工作流模板（含版本、描述、是否可执行）。"""
    return _list()


@mcp.tool()
def get_template_info(template_id: str) -> dict:
    """查看模板的契约：输入/输出 JSON Schema、处理流水线（DAG）概要。"""
    tdir = template_dir(template_id)
    wf = tdir / "workflow.json"
    if not wf.exists():
        return {"error": f"模板不存在: {template_id}"}
    meta = json.loads(wf.read_text(encoding="utf-8"))
    info: dict = {
        "id": meta.get("id"),
        "name": meta.get("name"),
        "description": meta.get("description"),
        "version": meta.get("version"),
        "dag": meta.get("dag"),
        "has_runner": (tdir / "scripts" / "run.py").exists(),
    }
    for key, fname in (("input_schema", "schema/input.schema.json"),
                       ("output_schema", "schema/output.schema.json")):
        f = tdir / fname
        if f.exists():
            info[key] = json.loads(f.read_text(encoding="utf-8"))
    return info


@mcp.tool()
def run_template(template_id: str, input_json: str) -> dict:
    """执行指定工作流模板。input_json 为符合该模板输入契约的 JSON 字符串（如财报分析模板需 company_name / report_path / report_type）。

    返回：success、data（结构化输出，含 human_review_required 标记）、report（报告文本）、artifacts（落盘路径）。
    注意：自动化执行会标记 review_note，请调用方核验关键数字。
    """
    return _run_template(template_id, input_json)


def main() -> None:
    ap = argparse.ArgumentParser(description="workflow-mcp：工作流模板 MCP Server")
    ap.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    args = ap.parse_args()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
