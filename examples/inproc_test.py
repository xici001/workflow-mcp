"""进程内测试：用 fastmcp.Client 直连 workflow_mcp 服务（绕过 stdio 管道）。

覆盖：工具枚举 / list_templates / get_template_info / 异步执行（run_template_async + get_task_status 轮询）。
"""
import asyncio
import json

from fastmcp import Client

from workflow_mcp.server import mcp


def _sample_input() -> str:
    return json.dumps({
        "company_name": "星海智能科技股份",
        "report_path": "examples/sample-report.pdf",
        "report_type": "annual",
        "industry": "智能制造",
    }, ensure_ascii=False)


def _print_result(out: dict) -> None:
    print("success:", out.get("success"))
    if out.get("success"):
        print("指标:", {k: v for k, v in out["data"].get("metrics", {}).items()})
        print("风险信号:", out["data"].get("risk_signals"))
        print("human_review_required:", out["data"].get("human_review_required"))
        print("报告长度:", len(out.get("report", "")), "字符")
    else:
        print("error:", out.get("error"))


async def test_async(client: Client) -> None:
    """异步执行 + 轮询（模拟 WorkBuddy 等带请求超时限制的客户端用法）。"""
    print("[run_template_async] 提交异步任务（真实调用 OpenRouter）...")
    res = await client.call_tool(
        "run_template_async",
        {"template_id": "financial-report-analysis", "input_json": _sample_input()},
    )
    task = res.data if hasattr(res, "data") else res
    task_id = task["task_id"]
    print("task_id:", task_id, "| 初始状态:", task["status"])

    for i in range(60):
        await asyncio.sleep(3)
        res = await client.call_tool("get_task_status", {"task_id": task_id})
        st = res.data if hasattr(res, "data") else res
        if st["status"] in ("done", "error"):
            print("最终状态:", st["status"])
            if st["status"] == "done":
                _print_result(st["result"])
            else:
                print("error:", st.get("result", {}).get("error"))
            return
        if i % 5 == 0:
            print(f"  [{i * 3}s] 轮询中... status={st['status']}")
    print("超时：60 次轮询未完成")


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

        await test_async(client)


if __name__ == "__main__":
    asyncio.run(main())
