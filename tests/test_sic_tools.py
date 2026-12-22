"""Tests for sic-escrow-pydantic-ai safety guards and agent lifecycle."""

import unittest

from sic_escrow_pydantic_ai import SicMcpClient, SicSafetyError, SicToolset


class _FakeClient(SicMcpClient):
    def __init__(self, *, allow_writes: bool = False, allow_mainnet: bool = False, rpc_url: str = "http://127.0.0.1:8545"):
        super().__init__(rpc_url=rpc_url, allow_writes=allow_writes, allow_mainnet=allow_mainnet)
        self.calls: list[tuple[str, dict]] = []

    def start(self) -> None:
        return None

    def _rpc(self, method: str, params: dict):
        if method == "tools/call":
            self.calls.append((params["name"], params["arguments"]))
            return {"ok": True, "tool": params["name"], "args": params["arguments"]}
        return {}


class TestSicSafetyAndLifecycle(unittest.TestCase):
    def test_blocks_writes_by_default(self):
        client = _FakeClient(allow_writes=False)
        tools = SicToolset(client)
        self.assertTrue(tools.sic_quote("25")["ok"])
        with self.assertRaises(SicSafetyError):
            tools.sic_post_task("Test", "Spec", "10")

    def test_blocks_mainnet_unless_explicit(self):
        client = SicMcpClient(rpc_url="https://mainnet.base.org", allow_mainnet=False)
        with self.assertRaises(SicSafetyError):
            client._build_env()

    def test_full_agent_hire_and_pay_lifecycle(self):
        poster = SicToolset(_FakeClient(allow_writes=True))
        worker = SicToolset(_FakeClient(allow_writes=True))

        q = poster.sic_quote("10")
        p = poster.sic_post_task("Summarize URL", "Return clean markdown", "10")
        c = worker.sic_claim(1)
        s = worker.sic_submit(1, "Markdown summary delivered")
        a = poster.sic_accept(1)

        self.assertEqual(q["tool"], "sic_quote")
        self.assertEqual(p["tool"], "sic_post_task")
        self.assertEqual(c["tool"], "sic_claim")
        self.assertEqual(s["tool"], "sic_submit")
        self.assertEqual(a["tool"], "sic_accept")


if __name__ == "__main__":
    unittest.main()
