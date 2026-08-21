"""模板执行器：把输入 JSON 写入临时文件，以子进程运行模板 scripts/run.py，收集输出。

执行约定：
- 以模板目录为工作目录运行 `python run.py <input.json> -o output --auto-review`
- 输入文件用完即删；输出落盘在模板的 output/（README 中说明）
- 超时默认 300 秒
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

TIMEOUT = 600


def run_template(template_id: str, input_json: str | dict) -> dict:
    """执行指定模板，返回 {success, data?, report?, artifacts?, log?, error?}。"""
    from .templates_registry import template_dir

    tdir = template_dir(template_id)
    if not (tdir / "workflow.json").exists():
        return {"success": False, "error": f"模板不存在: {template_id}"}
    runner = tdir / "scripts" / "run.py"
    if not runner.exists():
        return {"success": False, "error": f"模板 {template_id} 暂未提供可执行脚本（scripts/run.py）"}

    # 输入归一化
    if isinstance(input_json, str):
        try:
            input_data = json.loads(input_json)
        except json.JSONDecodeError as e:
            return {"success": False, "error": f"input_json 不是合法 JSON：{e}"}
    else:
        input_data = input_json

    # 临时输入文件（模板根目录，用完即删）
    in_file = tdir / f".mcp_input_{uuid.uuid4().hex[:8]}.json"
    in_file.write_text(json.dumps(input_data, ensure_ascii=False, indent=2), encoding="utf-8")
    out_dir = tdir / "output"

    try:
        proc = subprocess.run(
            [sys.executable, str(runner), str(in_file), "-o", str(out_dir), "--auto-review"],
            cwd=str(tdir),
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        log = (proc.stdout or "")[-3000:] + "\n" + (proc.stderr or "")[-2000:]
        if proc.returncode != 0:
            return {
                "success": False,
                "error": f"模板运行失败（exit {proc.returncode}）",
                "log": log,
            }

        result: dict = {"success": True, "log": log}
        data_file = out_dir / "data.json"
        report_file = out_dir / "report.md"
        if data_file.exists():
            result["data"] = json.loads(data_file.read_text(encoding="utf-8"))
        if report_file.exists():
            result["report"] = report_file.read_text(encoding="utf-8")
        result["artifacts"] = {
            "data": str(data_file),
            "report": str(report_file),
        }
        return result
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"模板运行超时（>{TIMEOUT}s）"}
    finally:
        in_file.unlink(missing_ok=True)
