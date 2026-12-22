"""Safe-by-default stdio MCP client for `npx -y sic-escrow-mcp`."""

import json
import os
import subprocess
from typing import Any


class SicSafetyError(Exception):
    """Raised when a safety guard blocks an unsafe write or mainnet action."""


class SicMcpClient:
    """Minimal JSON-RPC 2.0 stdio client for `npx -y sic-escrow-mcp`."""

    WRITE_TOOLS = {
        "sic_post_task",
        "sic_assign_worker",
        "sic_claim",
        "sic_submit",
        "sic_accept",
        "sic_dispute",
        "sic_refund",
        "sic_cancel",
        "sic_finalize",
        "sic_resolve",
    }

    def __init__(
        self,
        *,
        rpc_url: str = "http://127.0.0.1:8545",
        allow_writes: bool = False,
        allow_mainnet: bool = False,
        private_key: str | None = None,
        escrow_address: str | None = None,
        usdc_address: str | None = None,
        max_task_usdc: str | None = None,
        command: list[str] | None = None,
    ) -> None:
        self.rpc_url = rpc_url
        self.allow_writes = allow_writes
        self.allow_mainnet = allow_mainnet
        self._private_key = private_key
        self.escrow_address = escrow_address
        self.usdc_address = usdc_address
        self.max_task_usdc = max_task_usdc
        self.command = command or ["npx", "-y", "sic-escrow-mcp"]
        self._proc: subprocess.Popen[str] | None = None
        self._req_id = 0

    def _build_env(self) -> dict[str, str]:
        if "mainnet.base.org" in self.rpc_url.lower() and not self.allow_mainnet:
            raise SicSafetyError(
                "Refusing Base mainnet RPC unless allow_mainnet=True (SIC_MAINNET=true)."
            )
        env = os.environ.copy()
        env["SIC_RPC_URL"] = self.rpc_url
        env["SIC_MCP_ALLOW_WRITES"] = "true" if self.allow_writes else "false"
        env["SIC_MAINNET"] = "true" if self.allow_mainnet else "false"
        if self._private_key:
            env["SIC_PRIVATE_KEY"] = self._private_key
        if self.escrow_address:
            env["SIC_ESCROW_ADDRESS"] = self.escrow_address
        if self.usdc_address:
            env["SIC_USDC_ADDRESS"] = self.usdc_address
        if self.max_task_usdc:
            env["SIC_MCP_MAX_TASK_USDC"] = self.max_task_usdc
        return env

    def start(self) -> None:
        """Spawn the MCP server process and perform MCP initialize handshake."""
        if self._proc is not None:
            return
        env = self._build_env()
        self._proc = subprocess.Popen(
            self.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "sic-escrow-pydantic-ai", "version": "0.1.0"},
            },
        )
        self._notify("notifications/initialized", {})

    def close(self) -> None:
        """Terminate the MCP subprocess cleanly."""
        if self._proc is not None:
            self._proc.terminate()
            self._proc.wait(timeout=5)
            self._proc = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        if not self._proc or not self._proc.stdin:
            raise RuntimeError("MCP process not started.")
        msg = json.dumps({"jsonrpc": "2.0", "method": method, "params": params})
        self._proc.stdin.write(msg + "\n")
        self._proc.stdin.flush()

    def _rpc(self, method: str, params: dict[str, Any]) -> Any:
        if not self._proc or not self._proc.stdin or not self._proc.stdout:
            raise RuntimeError("MCP process not started.")
        self._req_id += 1
        req_id = self._req_id
        msg = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})
        self._proc.stdin.write(msg + "\n")
        self._proc.stdin.flush()

        while True:
            line = self._proc.stdout.readline()
            if not line:
                err = self._proc.stderr.read() if self._proc.stderr else ""
                raise RuntimeError(f"MCP server closed unexpectedly: {err}")
            resp = json.loads(line)
            if resp.get("id") == req_id:
                if "error" in resp:
                    raise RuntimeError(f"MCP error: {resp['error']}")
                return resp.get("result")

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        """Call a SIC MCP tool with write/mainnet safety guards enforced."""
        if name in self.WRITE_TOOLS and not self.allow_writes:
            raise SicSafetyError(
                f"Write tool '{name}' blocked: set allow_writes=True (SIC_MCP_ALLOW_WRITES=true) to enable."
            )
        if self._proc is None:
            self.start()
        return self._rpc("tools/call", {"name": name, "arguments": arguments or {}})
