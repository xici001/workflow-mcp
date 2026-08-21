"""模板注册表：扫描 workflow-templates 仓库，读取每个模板的契约元数据。

workflow-templates 仓库位置可用环境变量 WORKFLOW_TEMPLATES_HOME 覆盖。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

TEMPLATES_HOME = Path(os.environ.get("WORKFLOW_TEMPLATES_HOME", r"E:\NEMB\workflow-templates"))
TEMPLATES_DIR = TEMPLATES_HOME / "templates"


def list_templates() -> list[dict]:
    """扫描 templates/ 下所有含 workflow.json 的目录。"""
    out: list[dict] = []
    if not TEMPLATES_DIR.is_dir():
        return out
    for d in sorted(TEMPLATES_DIR.iterdir()):
        if not d.is_dir():
            continue
        wf = d / "workflow.json"
        if not wf.exists():
            continue
        meta = json.loads(wf.read_text(encoding="utf-8"))
        out.append({
            "id": meta.get("id", d.name),
            "name": meta.get("name", d.name),
            "description": meta.get("description", ""),
            "version": meta.get("version", ""),
            "has_runner": (d / "scripts" / "run.py").exists(),
        })
    return out


def get_template(template_id: str) -> dict | None:
    """按 id 查找模板。"""
    for t in list_templates():
        if t["id"] == template_id:
            return t
    return None


def template_dir(template_id: str) -> Path:
    """返回模板目录（不校验存在性）。"""
    return TEMPLATES_DIR / template_id
