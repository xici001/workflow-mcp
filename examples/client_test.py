"""通过 MCP stdio 协议调用 workflow-mcp 的端到端测试。

用法：
    python examples/client_test.py
"""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


async def main() -> None:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "workflow_mcp.server"],
        cwd=PROJECT_ROOT,
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print(f"[工具] 共 {len(tools.tools)} 个：")
            for t in tools.tools:
                print(f"  - {t.name}: {t.description.splitlines()[0]}")

            res = await session.call_tool("list_templates", {})
            print("\n[list_templates]", res.content[0].text)

            res = await session.call_tool(
                "get_template_info", {"template_id": "financial-report-analysis"})
            print("\n[get_template_info] 前 260 字符：", res.content[0].text[:260])

            # 用仓库自带的示例财报执行一次真实模板
            sample_input = json.dumps({
                "company_name": "星海智能科技股份",
                "report_path": "examples/sample-report.pdf",
                "report_type": "annual",
                "industry": "智能制造",
            }, ensure_ascii=False)
            print("\n[run_template] 正在执行财报分析模板（调用 OpenRouter，约 30-60s）...")
            res = await session.call_tool(
                "run_template",
                {"template_id": "financial-report-analysis", "input_json": sample_input},
            )
            out = json.loads(res.content[0].text)
            print("success:", out.get("success"))
            if out.get("success"):
                data = out["data"]
                print("指标:", {k: v for k, v in data.get("metrics", {}).items()})
                print("风险信号:", data.get("risk_signals"))
                print("human_review_required:", data.get("human_review_required"))
                print("报告长度:", len(out.get("report", "")), "字符")
            else:
                print("error:", out.get("error"))
                print("log:", out.get("log", "")[-500:])


if __name__ == "__main__":
    asyncio.run(main())
