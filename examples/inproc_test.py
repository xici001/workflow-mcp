"""进程内测试：用 fastmcp.Client 直连 workflow_mcp 服务（绕过 stdio 管道）。"""
import asyncio
import json

from fastmcp import Client

from workflow_mcp.server import mcp


async def main() -> None:
    async with Client(mcp) as client:
        tools = await client.list_tools()
        print("[工具]", len(tools), "个:", [t.name for t in tools])

        res = await client.call_tool("list_templates", {})
        print("[list_templates]", res.data if hasattr(res, "data") else res)

        res = await client.call_tool(
            "get_template_info", {"template_id": "financial-report-analysis"})
        info = res.data if hasattr(res, "data") else res
        print("[get_template_info] dag 节点数:", len(info.get("dag", {}).get("nodes", [])))

        sample = json.dumps({
            "company_name": "星海智能科技股份",
            "report_path": "examples/sample-report.pdf",
            "report_type": "annual",
            "industry": "智能制造",
        }, ensure_ascii=False)
        print("[run_template] 执行中（真实调用 OpenRouter，约 1-2 分钟）...")
        res = await client.call_tool(
            "run_template",
            {"template_id": "financial-report-analysis", "input_json": sample},
        )
        out = res.data if hasattr(res, "data") else res
        print("success:", out.get("success"))
        if out.get("success"):
            data = out["data"]
            print("指标:", {k: v for k, v in data.get("metrics", {}).items()})
            print("风险信号:", data.get("risk_signals"))
            print("human_review_required:", data.get("human_review_required"))
            print("报告长度:", len(out.get("report", "")), "字符")
        else:
            print("error:", out.get("error"))
            print("log:", (out.get("log") or "")[-600:])


if __name__ == "__main__":
    asyncio.run(main())
