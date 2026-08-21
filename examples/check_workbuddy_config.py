"""WorkBuddy 接入自检：按 ~/.workbuddy/mcp.json 中 workflow-mcp 的配置原样拉起 server，
走 stdio 协议握手并调用工具，验证「WorkBuddy 视角」下的接入可用性。

用法：
    python examples/check_workbuddy_config.py
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MCP_CONFIG = Path.home() / ".workbuddy" / "mcp.json"
SERVER_NAME = "workflow-mcp"


async def call_with_retry(session: ClientSession, name: str, args: dict, retries: int = 2) -> dict:
    """调用 MCP 工具；stdio 管道偶发丢消息导致空 content 时自动重试。"""
    for attempt in range(retries + 1):
        res = await session.call_tool(name, args)
        if res.content:
            return json.loads(res.content[0].text)
        print(f"[retry] {name} 返回空响应，第 {attempt + 1} 次重试")
    raise RuntimeError(f"{name} 连续返回空响应")


async def main() -> int:
    config = json.loads(MCP_CONFIG.read_text(encoding="utf-8"))
    entry = config.get("mcpServers", {}).get(SERVER_NAME)
    if entry is None:
        print(f"[FAIL] {MCP_CONFIG} 中未找到 {SERVER_NAME} 配置")
        return 1
    if entry.get("disabled"):
        print(f"[FAIL] {SERVER_NAME} 处于 disabled 状态")
        return 1

    params = StdioServerParameters(
        command=entry["command"],
        args=entry.get("args", []),
        env=entry.get("env"),
        cwd=entry.get("cwd"),
    )
    print(f"[配置] {entry['command']} {' '.join(entry.get('args', []))} (cwd={entry.get('cwd')})")

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("[ok] 协议握手成功")

            tools = await session.list_tools()
            names = [t.name for t in tools.tools]
            print(f"[ok] 工具 {len(names)} 个: {names}")

            templates = await call_with_retry(session, "list_templates", {})
            print(f"[ok] list_templates 返回 {len(templates)} 个模板")

            info = await call_with_retry(
                session, "get_template_info", {"template_id": "financial-report-analysis"})
            print(f"[ok] get_template_info: {info.get('name')} v{info.get('version')}")

    print("[PASS] workflow-mcp 接入 WorkBuddy 配置验证通过")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
