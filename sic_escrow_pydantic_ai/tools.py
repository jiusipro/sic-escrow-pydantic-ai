"""Typed PydanticAI toolset wrapping sic-escrow-mcp tools."""

from typing import Any

from .client import SicMcpClient


class SicToolset:
    """High-level Python / PydanticAI toolset for SIC escrow operations."""

    def __init__(self, client: SicMcpClient) -> None:
        self.client = client

    def sic_config(self) -> Any:
        """Read current SIC escrow configuration, chainId, and feeBps."""
        return self.client.call_tool("sic_config", {})

    def sic_quote(self, amount_usdc: str) -> Any:
        """Quote payout and 0.50% protocol fee for a task amount in USDC."""
        return self.client.call_tool("sic_quote", {"amountUsdc": amount_usdc})

    def sic_list_tasks(self, limit: int = 20) -> Any:
        """List recent SIC tasks from the escrow contract."""
        return self.client.call_tool("sic_list_tasks", {"limit": limit})

    def sic_read_task(self, task_id: int) -> Any:
        """Read full on-chain details of a SIC task by ID."""
        return self.client.call_tool("sic_read_task", {"taskId": task_id})

    def sic_post_task(self, title: str, spec: str, amount_usdc: str, review_seconds: int = 259200) -> Any:
        """Post and fund a new SIC escrow task (requires allow_writes=True)."""
        return self.client.call_tool(
            "sic_post_task",
            {
                "title": title,
                "spec": spec,
                "amountUsdc": amount_usdc,
                "reviewWindowSeconds": review_seconds,
            },
        )

    def sic_claim(self, task_id: int) -> Any:
        """Claim an open SIC task as the worker agent (requires allow_writes=True)."""
        return self.client.call_tool("sic_claim", {"taskId": task_id})

    def sic_submit(self, task_id: int, result: str) -> Any:
        """Submit deliverable text/hash for a claimed SIC task (requires allow_writes=True)."""
        return self.client.call_tool("sic_submit", {"taskId": task_id, "result": result})

    def sic_accept(self, task_id: int) -> Any:
        """Accept submitted work and release USDC payout to worker (requires allow_writes=True)."""
        return self.client.call_tool("sic_accept", {"taskId": task_id})

    def sic_refund(self, task_id: int) -> Any:
        """Refund an unassigned or expired SIC task back to poster (requires allow_writes=True)."""
        return self.client.call_tool("sic_refund", {"taskId": task_id})


def register_sic_tools(agent: Any, toolset: SicToolset) -> None:
    """Register all SIC tools onto a pydantic_ai.Agent instance."""
    for method in (
        toolset.sic_config,
        toolset.sic_quote,
        toolset.sic_list_tasks,
        toolset.sic_read_task,
        toolset.sic_post_task,
        toolset.sic_claim,
        toolset.sic_submit,
        toolset.sic_accept,
        toolset.sic_refund,
    ):
        agent.tool_plain(method)
