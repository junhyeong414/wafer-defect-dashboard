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


def draft(lead=1, first="retest", second="skip", third="skip", fourth="skip", **more):
    return {"content": json.dumps(dict(lead=lead, first=first, second=second, third=third, fourth=fourth, **more))}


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
        with patch.object(agent, "completion", side_effect=[action("get_wafer_summary", wafer_id="A"),
                          action("submit_investigation"), draft()]) as call:
            self.assertEqual(self.post().json()["steps"][0]["data"]["fail"], 1)
            messages = call.call_args_list[0].args[0]
            self.assertIn(self.body["question"], str(messages))
            self.assertNotIn('"dies"', str(messages))

    def test_bad_calls_and_budget(self):
        for invalid in [action("unknown"), action("get_wafer_summary", wafer_id="X"),
                        {"tool_calls": [None] * 9}, {"content": "근거 없는 추정"}]:
            with patch.object(agent, "completion", return_value=invalid):
                self.assertEqual(self.post().status_code, 502)
        with patch.object(agent, "calls", agent.deque([agent.time.monotonic()] * 60)):
            self.assertEqual(self.post().status_code, 502)

    def test_multistep_evidence_and_stream(self):
        actions = [action("rank_wafers_by_yield"), action("analyze_stacked_wafer"),
                   action("analyze_spatial_patterns", wafer_id="A"), action("analyze_bin_pareto", wafer_id="A"),
                   draft(4, "bin", "history")]
        body = {**self.body, "wafer_id": "B", "question": "최저 수율 웨이퍼 종합 조사"}
        with patch.object(agent, "completion", side_effect=actions) as call:
            response = client.post("/api/agent/investigate?stream=true", json=body)
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([e["step"]["name"] for e in events[:-1]], [a["tool_calls"][0]["function"]["name"] for a in actions[:-1]])
        self.assertEqual(call.call_count, 5)
        self.assertIn('"lowest":"A"', call.call_args_list[1].args[0][3]["content"])
        r = events[-1]["report"]
        self.assertEqual(r["target"], "A")
        self.assertIn("Bin 7", r["findings"][0])
        self.assertIn("수율 0.0%", r["summary"][1])
        self.assertIn("확인 불가", r["limits"])

    def test_invalid_report_rejected(self):
        for invalid in [draft(99), draft(first="장비 확정"), draft(summary="수율 97%")]:
            with patch.object(agent, "completion", side_effect=[
                action("get_wafer_summary", wafer_id="A"), action("submit_investigation"), invalid]):
                self.assertEqual(self.post().status_code, 502)

    def test_comparison_keeps_requested_subject_and_all_quadrants(self):
        with patch.object(agent, "completion", side_effect=[action("rank_wafers_by_yield"),
                          action("analyze_quadrants", wafer_id="B"), draft()]) as call:
            result = self.post(wafer_id="B", question="수율 비교와 현재 웨이퍼 사분면 분석").json()["report"]
        self.assertEqual(result["target"], "B")
        self.assertIn("수율 100.0%", result["summary"][1])
        self.assertIn("Q4", call.call_args_list[-1].args[0][1]["content"])

    def test_lowest_requires_a_tested_wafer(self):
        token = upload(CSV.replace("FAIL", "INACTIVE").replace("PASS", "INACTIVE"))["agent"]["session_id"]
        with patch.object(agent, "completion", side_effect=[action("rank_wafers_by_yield"), draft()]):
            result = self.post(session_id=token, question="최저 수율 종합 조사").json()
        self.assertEqual(len(result["steps"]), 1)
        self.assertIsNone(result["report"]["target"])
        self.assertIn("미검사 2장", result["report"]["findings"][0])

    def test_lowest_rejects_a_different_wafer(self):
        with patch.object(agent.yield_tools, "execute", wraps=agent.yield_tools.execute) as run, \
                patch.object(agent, "completion", side_effect=[action("rank_wafers_by_yield"),
                          action("analyze_bin_pareto", wafer_id="B")]):
            response = self.post(question="최저 수율 웨이퍼 Bin")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("report", response.json())

    def test_free_text_cannot_supply_evidence(self):
        chosen = action("get_wafer_summary", wafer_id="A")
        chosen["content"] = "수율 97% 장비 이상 확정"
        with patch.object(agent, "completion", side_effect=[
                chosen, action("submit_investigation"), draft(first="sampling")]):
            result = self.post().json()["report"]
        self.assertNotIn("97%", str(result))
        self.assertNotIn("확정", str(result))

    def test_tool_and_round_limits(self):
        with patch.object(agent, "completion", return_value=action("rank_wafers_by_yield")):
            for limit, value in [("MAX_TOOLS", 0), ("MAX_ROUNDS", 1)]:
                with patch.object(agent, limit, value):
                    self.assertEqual(self.post().status_code, 502)

    def test_one_retry_only_and_no_fabricated_step(self):
        with patch.object(agent, "completion", side_effect=[agent.OutputLimit(), action("analyze_bin_pareto", wafer_id="A"), draft()]):
            self.assertEqual(len(self.post(question="Bin").json()["steps"]), 1)
        with patch.object(agent, "completion", side_effect=agent.OutputLimit()) as call:
            self.assertEqual(self.post().status_code, 502)
            self.assertEqual(call.call_count, 2)
