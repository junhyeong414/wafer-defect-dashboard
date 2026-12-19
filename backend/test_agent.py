import os
import json
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

from backend import agent
from backend.main import app

client = TestClient(app)
CSV = "wafer_id,die_x,die_y,status,bin\nA,1,0,FAIL,7\nB,1,0,PASS,1"


def action(name, **args):
    return {"role": "assistant", "tool_calls": [{"id": "call_" + name, "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}]}


def upload(csv=CSV):
    return client.post("/api/analyze", files={"file": ("example.csv", csv)}).json()


class AgentTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, OPENAI_API_KEY="unit-test-only", AGENT_PROVIDER="openai")
        env.start()
        self.addCleanup(env.stop)
        self.data = upload()
        self.body = {"session_id": self.data["agent"]["session_id"], "wafer_id": "A", "question": "수율을 조사해 줘"}

    def post(self, **extra):
        return client.post("/api/agent/investigate", json={**self.body, **extra})

    def test_key_not_exposed_or_required_for_dashboard(self):
        self.assertNotIn("unit-test-only", str(self.data))
        with patch.dict(os.environ, OPENAI_API_KEY=""):
            self.assertIsNone(upload()["agent"]["session_id"])
            self.assertFalse(client.get("/api/agent/status").json()["enabled"])
            self.assertEqual(self.post().status_code, 503)

    def test_isolated_and_expired_sessions(self):
        other = upload(CSV.replace("FAIL", "PASS"))["agent"]["session_id"]
        first = agent.sessions.get(self.body["session_id"])
        self.assertEqual(first.wafers["A"]["kpis"]["fail_die"], 1)
        self.assertEqual(agent.sessions.get(other).wafers["A"]["kpis"]["fail_die"], 0)
        with patch.object(agent.time, "monotonic", return_value=first.expires + 1):
            self.assertEqual(self.post().status_code, 410)

    def test_invalid_requests(self):
        for args in ({"question": " "}, {"question": "a"*1201}, {"wafer_id": "Z"}, {"model": "other"}):
            self.assertEqual(self.post(**args).status_code, 422)
        self.assertEqual(self.post(session_id="missing").status_code, 410)

    def test_transport_error_is_sanitized(self):
        with patch.object(httpx.AsyncClient, "post", side_effect=httpx.ConnectError("unit-test-only")):
            response = self.post()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("unit-test-only", response.text)

    def test_message_delivery(self):
        with patch.object(agent, "completion", return_value=action("get_wafer_summary", wafer_id="A")) as call:
            self.assertEqual(self.post().json()["steps"][0]["data"]["fail"], 1)
            messages = call.call_args.args[0]
            self.assertIn(self.body["question"], str(messages))
            self.assertNotIn('"dies"', str(messages))

    def test_bad_calls_and_budget(self):
        for invalid in [action("unknown"), action("get_wafer_summary", wafer_id="X"),
                        {"tool_calls": [None] * 9}, {"content": "근거 없는 추정"}]:
            with patch.object(agent, "completion", return_value=invalid):
                self.assertEqual(self.post().status_code, 502)
        with patch.object(agent, "calls", agent.deque([agent.time.monotonic()] * 60)):
            self.assertEqual(self.post().status_code, 502)
