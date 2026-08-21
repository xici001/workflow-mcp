"""workflow-mcp：把 workflow-templates 仓库中的 AI 工作流模板暴露为 MCP 工具。

工具（Tools）：
    list_templates         列出仓库内所有可用模板
    get_template_info      查看模板的输入-处理-输出契约（JSON Schema + DAG 概要）
    run_template           执行指定模板（同步；适合耗时短的模板）
    run_template_async     异步提交模板任务，立即返回 task_id（适合 WorkBuddy 等有请求超时限制的客户端）
    get_task_status        查询异步任务状态（running / done / error）

运行：
    python -m workflow_mcp.server                 # stdio（默认）
    python -m workflow_mcp.server --transport streamable-http
"""

from __future__ import annotations

import argparse
import json
import threading
import uuid

from fastmcp import FastMCP

from .runner import run_template as _run_template
from .templates_registry import get_template, list_templates as _list, template_dir

mcp = FastMCP(
    "workflow-mcp",
    version="0.1.0",
    instructions="把 workflow-templates 仓库中的 AI 工作流模板暴露为可调用工具：列出模板、查看输入/输出契约、执行模板产出结构化结果。长耗时模板请用 run_template_async + get_task_status 异步执行。",
)

# 异步任务表（进程内内存态；v0.2 计划落库支持跨会话查询）
_tasks: dict[str, dict] = {}
_tasks_lock = threading.Lock()
_MAX_TASKS = 100


def _prune_tasks() -> None:
    """简单清理：超出上限时移除最早的已完成任务。"""
    if len(_tasks) <= _MAX_TASKS:
        return
    done_ids = [tid for tid, t in _tasks.items() if t["status"] in ("done", "error")]
    for tid in done_ids[: len(_tasks) - _MAX_TASKS]:
        _tasks.pop(tid, None)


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
    长耗时模板（如含多次 LLM 调用）在带请求超时限制的客户端下请改用 run_template_async。
    """
    return _run_template(template_id, input_json)


@mcp.tool()
def run_template_async(template_id: str, input_json: str) -> dict:
    """异步执行指定模板：立即返回 task_id，执行在后台进行，用 get_task_status 轮询结果。

    适用场景：WorkBuddy / Claude Desktop 等客户端对单次工具调用有请求超时限制，
    而模板真实执行（多次 LLM 调用）可能超过该限制。
    """
    with _tasks_lock:
        task_id = uuid.uuid4().hex[:8]
        _tasks[task_id] = {
            "task_id": task_id,
            "template_id": template_id,
            "status": "running",
            "result": None,
        }
        _prune_tasks()

    def _run() -> None:
        try:
            result = _run_template(template_id, input_json)
            with _tasks_lock:
                _tasks[task_id]["status"] = "done"
                _tasks[task_id]["result"] = result
        except Exception as e:  # 兜底：任何异常都落到 error 状态
            with _tasks_lock:
                _tasks[task_id]["status"] = "error"
                _tasks[task_id]["result"] = {"success": False, "error": str(e)}

    threading.Thread(target=_run, daemon=True, name=f"task-{task_id}").start()
    return {"task_id": task_id, "template_id": template_id, "status": "running"}


@mcp.tool()
def get_task_status(task_id: str) -> dict:
    """查询异步任务状态：running / done / error；done 时返回完整结果（同 run_template 返回结构）。"""
    with _tasks_lock:
        task = _tasks.get(task_id)
    if task is None:
        return {"error": f"未知任务: {task_id}"}
    out: dict = {"task_id": task_id, "template_id": task["template_id"], "status": task["status"]}
    if task["status"] in ("done", "error") and task["result"] is not None:
        out["result"] = task["result"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="workflow-mcp：工作流模板 MCP Server")
    ap.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    args = ap.parse_args()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
