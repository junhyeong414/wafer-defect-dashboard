import os
import json
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

from backend import access, agent
from backend.main import app

AUTH = "Bearer " + "a" * 40
client = TestClient(app, headers={"Authorization": AUTH})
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
        env = patch.dict(os.environ, OPENAI_API_KEY="unit-test-only", AGENT_PROVIDER="openai",
                         OPENAI_MODEL="gpt-5.4-mini", AGENT_DAILY_BUDGET_CENTS="100",
                         AGENT_ACCESS_CODES="a" * 40 + "," + "b" * 40, RENDER="")
        env.start()
        self.addCleanup(env.stop)
        # Requests in other tests must not exhaust this test's hourly budget.
        budget = patch.object(access, "limits", access.Limits())
        budget.start()
        self.addCleanup(budget.stop)
        self.data = upload()
        self.body = {"session_id": self.data["agent"]["session_id"], "wafer_id": "A", "question": "수율을 조사해 줘"}

    def post(self, **extra):
        return client.post("/api/agent/investigate", json={**self.body, **extra})

    def test_paid_agent_fails_closed(self):
        for values in [{"AGENT_ACCESS_CODES": ""}, {"AGENT_ACCESS_CODES": "too-short"},
                       {"AGENT_ACCESS_CODES": "sk-" + "r" * 40},
                       {"AGENT_DAILY_BUDGET_CENTS": "-1"}, {"AGENT_DAILY_BUDGET_CENTS": "bad"},
                       {"OPENAI_MODEL": "unpriced"}, {"AGENT_PROVIDER": "typo"},
                       {"RENDER": "true", "AGENT_PROVIDER": "local"}]:
            with self.subTest(values=values), patch.dict(os.environ, values), patch.object(agent, "completion") as call:
                result = upload()
                self.assertEqual(result["kpis"]["fail_die"], 1)
                self.assertFalse(result["agent"]["enabled"])
                self.assertIsNone(result["agent"]["session_id"])
                self.assertEqual(self.post().status_code, 503)
                call.assert_not_called()

    def test_code_required_upload_and_session_binding(self):
        visitor = TestClient(app)
        other = {"Authorization": "Bearer " + "b" * 40}
        self.assertIsNone(visitor.get("/api/demo").json()["agent"]["session_id"])
        files = {"file": ("example.csv", CSV)}
        result = visitor.post("/api/analyze", files=files)
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertIsNone(result.json()["agent"]["session_id"])
        wrong = {"Authorization": "Bearer wrong"}
        self.assertEqual(visitor.post("/api/analyze", files=files, headers=wrong).status_code, 401)
        with patch.object(agent, "completion") as call:
            for headers, status in [({}, 401), (wrong, 401), (other, 410)]:
                res = visitor.post("/api/agent/investigate?stream=true", json=self.body, headers=headers)
                self.assertEqual(res.status_code, status)
                self.assertNotIn("report", res.text)
            with patch.object(agent, "sessions", agent.SessionStore()):
                res = self.post()
                self.assertEqual(res.status_code, 410)
                self.assertIn("다시 업로드", res.text)
            call.assert_not_called()

    def test_user_and_server_limits_and_expiry(self):
        limits = access.limits
        cfg = agent.status()
        with patch.dict(os.environ, AGENT_DAILY_BUDGET_CENTS="500"):
            for user in "abc":
                for _ in range(20):
                    limits.reserve(user, cfg)
                with self.assertRaises(access.LimitError):
                    limits.reserve(user, cfg)
            with self.assertRaises(access.LimitError):
                limits.reserve("d", cfg)
            with patch.object(access.time, "monotonic", return_value=agent.time.monotonic() + 3601):
                limits.reserve("a", cfg)

    def test_paid_budget_counts_failures_and_resets_after_24h(self):
        with patch.dict(os.environ, AGENT_DAILY_BUDGET_CENTS="3"), patch.object(
                agent, "completion", side_effect=agent.AgentError("mock failure")) as call:
            self.assertEqual(self.post().status_code, 502)
            self.assertEqual(self.post().status_code, 429)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(access.limits.spending[0][1], 28050)
            with patch.object(access.time, "monotonic", return_value=agent.time.monotonic() + 86401):
                access.limits.reserve("other", agent.status())
            self.assertEqual(len(access.limits.spending), 1)

    def test_active_slots_release_after_error(self):
        owner = access.identity(AUTH)
        with access.limits.slot(owner), patch.object(agent, "completion") as call:
            self.assertEqual(self.post().status_code, 429)
            with access.limits.slot("second"), self.assertRaises(access.LimitError):
                with access.limits.slot("third"):
                    self.fail("too many concurrent users")
            call.assert_not_called()
        with patch.object(agent, "completion", side_effect=agent.AgentError("mock failure")):
            self.assertEqual(self.post().status_code, 502)
        self.assertFalse(access.limits.active)

    def test_openai_chat_contract_and_no_secret_in_model_context(self):
        request = httpx.Request("POST", "https://example.invalid")
        for name in access.PRICES:
            with patch.dict(os.environ, OPENAI_MODEL=name), patch.object(httpx.AsyncClient, "post", side_effect=[
                    httpx.Response(200, request=request, json={"choices": [{"message": message}]})
                    for message in [action("rank_wafers_by_yield"), draft()]]) as post:
                result = self.post(question="수율이 가장 낮은 웨이퍼를 찾아줘.")
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json()["report"]["target"], "A")
                self.assertEqual(post.call_count, 2)
                first, second = post.call_args_list
                self.assertEqual(first.args[0], "https://api.openai.com/v1/chat/completions")
                options = first.kwargs["json"]
                self.assertEqual(options["model"], name)
                self.assertEqual(options["tool_choice"], "required")
                self.assertFalse(options["parallel_tool_calls"])
                self.assertEqual(options["reasoning_effort"], "none")
                self.assertFalse(options["store"])
                self.assertTrue(all(t["function"]["strict"] for t in options["tools"]))
                self.assertEqual(len(agent.yield_tools.schemas()), 6)
                self.assertTrue(second.kwargs["json"]["response_format"]["json_schema"]["strict"])
                for message in [options, second.kwargs["json"], result.json()]:
                    self.assertNotIn("a" * 40, json.dumps(message))
                    self.assertNotIn("unit-test-only", json.dumps(message))

    def test_provider_rate_limit_and_unavailable(self):
        req = httpx.Request("POST", "https://example.invalid")
        for status, phrase in [(429, "사용 한도"), (503, "일시 장애")]:
            with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(status, request=req)):
                res = self.post()
                self.assertEqual(res.status_code, 502)
                self.assertIn(phrase, res.text)
                self.assertNotIn("report", res.text)

    def test_key_not_exposed_or_required_for_dashboard(self):
        self.assertNotIn("unit-test-only", str(self.data))
        with patch.dict(os.environ, OPENAI_API_KEY=""):
            self.assertIsNone(upload()["agent"]["session_id"])
            self.assertFalse(client.get("/api/agent/status").json()["enabled"])
            self.assertEqual(self.post().status_code, 503)

    def test_shared_selection_and_mixed_lots(self):
        csv = ("wafer_id,die_x,die_y,status,lot_id\nA,0,0,FAIL,01\nB,0,0,PASS,02\n"
               "C,0,0,FAIL,02\nD,1,0,INACTIVE,")
        token = upload(csv)["agent"]["session_id"]
        for ids, mixed, mismatch, scope, repeats in [
            (["C", "B"], False, False, "선택 2 / 4장", 0),
            (["A", "C"], True, False, "선택 2 / 4장", 1),
            (["B", "C", "D"], False, True, "선택 3 / 4장", 0),
            (None, True, True, "전체 4장", 1),
        ]:
            with patch.object(agent, "completion", side_effect=[action("analyze_stacked_wafer"), draft(first="history")]):
                result = self.post(session_id=token, wafer_ids=ids, question="반복 불량 위치").json()
            step = result["steps"][0]
            report = result["report"]
            self.assertEqual(step["scope"], scope)
            self.assertEqual(step["data"]["repeat_count"], repeats)
            self.assertEqual(step["wafer_ids"], sorted(ids or list("ABCD")))
            self.assertIn(scope, str(report["summary"]))
            self.assertEqual("Lot 혼합" in str(report["summary"]), mixed)
            self.assertEqual("좌표 배치 불일치" in str(report["summary"]), mismatch)
            self.assertIn("물리적 위치 일치는 확인 불가", str(report["summary"]))
            if mixed:
                self.assertNotIn("공통 공정 경로", str(report["hypotheses"]))
            if ids == ["C", "B"]:
                self.assertIn("02 2장", str(report["summary"]))
                self.assertNotIn("01 1장", str(report["summary"]))
        with patch.object(agent, "completion", side_effect=[action("rank_wafers_by_yield"), draft()]):
            result = self.post(session_id=token, wafer_ids=["B", "C"], question="최저 수율").json()
        self.assertEqual(result["report"]["target"], "C")

    def test_invalid_scope_never_reverts_to_entire_file(self):
        with patch.object(agent, "completion") as call:
            for ids in ([], ["A", "A"], ["other"]):
                self.assertEqual(self.post(wafer_ids=ids).status_code, 422)
            self.assertEqual(self.post(question="같은 Lot 반복 불량").status_code, 422)
            call.assert_not_called()

    def test_no_defect_hypotheses_without_failures(self):
        for status in ("PASS", "INACTIVE"):
            token = upload(f"wafer_id,die_x,die_y,status\nA,0,0,{status}")["agent"]["session_id"]
            with patch.object(agent, "completion", side_effect=[action("analyze_bin_pareto", wafer_id="A"),
                              action("analyze_spatial_patterns", wafer_id="A"), draft(first="history")]):
                r = self.post(session_id=token, question="현재 웨이퍼의 Bin과 패턴").json()["report"]
            self.assertIn("미검사" if status == "INACTIVE" else "FAIL 없음", str(r["findings"]))
            self.assertIn("가설을 제시할 근거가 없습니다", str(r["hypotheses"]))
            self.assertNotIn("공통 공정 경로", str(r["hypotheses"]))

    def test_tool_failure_has_no_false_success(self):
        with patch.object(agent, "completion", return_value=action("analyze_stacked_wafer")), \
                patch.object(agent.yield_tools, "execute", side_effect=RuntimeError("private detail")):
            response = client.post("/api/agent/investigate?stream=true", json={**self.body, "question": "중첩"})
        self.assertEqual(set(response.json()), {"error"})
        self.assertNotIn("private detail", response.text)

    def test_current_target_cannot_drift(self):
        with patch.object(agent, "completion", return_value=action("analyze_bin_pareto", wafer_id="B")):
            response = self.post(question="현재 웨이퍼의 Bin")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("report", response.json())

    def test_multi_call_validated_before_execution(self):
        first = action("analyze_bin_pareto", wafer_id="A")["tool_calls"][0]
        second = action("analyze_spatial_patterns", wafer_id="A")["tool_calls"][0]
        question = "현재 웨이퍼의 불량 Bin과 공간 패턴을 분석해 줘."
        for bad in (first, dict(second, id=first["id"]), action("unlisted")["tool_calls"][0],
                    action("analyze_spatial_patterns", wafer_id="B")["tool_calls"][0]):
            with patch.object(agent.yield_tools, "execute") as run, patch.object(
                    agent, "completion", return_value={"tool_calls": [first, bad]}):
                self.assertEqual(self.post(question=question).status_code, 502)
                run.assert_not_called()
        with patch.object(agent, "completion", side_effect=[{"tool_calls": [first, second]}, draft()]):
            result = self.post(question=question).json()
        self.assertEqual([s["name"] for s in result["steps"]], ["analyze_bin_pareto", "analyze_spatial_patterns"])
        self.assertEqual(len(result["report"]["evidence"]), 2)

    def test_partial_batch_stream_stops_after_error(self):
        batch = action("analyze_bin_pareto", wafer_id="A")
        batch["tool_calls"].extend(action("analyze_spatial_patterns", wafer_id="A")["tool_calls"])
        execute = agent.yield_tools.execute

        def fail_second(wafers, name, args):
            if name == "analyze_spatial_patterns":
                raise RuntimeError("internal")
            return execute(wafers, name, args)

        with patch.object(agent, "completion", return_value=batch), patch.object(agent.yield_tools, "execute", fail_second):
            response = client.post("/api/agent/investigate?stream=true", json=self.body)
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([list(event) for event in events], [["step"], ["error"]])
        self.assertEqual(events[0]["step"]["name"], "analyze_bin_pareto")

    def test_isolated_and_expired_sessions(self):
        other = upload(CSV.replace("FAIL", "PASS"))["agent"]["session_id"]
        first = agent.sessions.get(self.body["session_id"], access.identity(AUTH))
        self.assertEqual(first.wafers["A"]["kpis"]["fail_die"], 1)
        self.assertEqual(agent.sessions.get(other, access.identity(AUTH)).wafers["A"]["kpis"]["fail_die"], 0)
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

    def test_provider_rejection_timeout_and_invalid_envelope(self):
        # Simulate transport responses. No credential or request leaves the test.
        request = httpx.Request("POST", "https://example.invalid")
        for params, detail in [
            ({"return_value": httpx.Response(401, request=request, text="unit-test-only")}, "인증 실패"),
            ({"side_effect": httpx.ReadTimeout("unit-test-only")}, "시간이 초과"),
            ({"return_value": httpx.Response(200, request=request, json={"choices": [None]})}, "응답 오류"),
        ]:
            with self.subTest(detail=detail), patch.object(httpx.AsyncClient, "post", **params):
                response = self.post()
                self.assertEqual(response.status_code, 502)
                self.assertIn(detail, response.json()["detail"])
                stream = client.post("/api/agent/investigate?stream=true", json=self.body)
                self.assertEqual(set(stream.json()), {"error"})
                self.assertIn(detail, stream.json()["error"])
                self.assertNotIn("unit-test-only", response.text + stream.text)

    def test_outgoing_payload_is_bounded_and_excludes_upload(self):
        for provider, token_key, cap in (("local", "max_tokens", 180), ("openai", "max_completion_tokens", 900)):
            responses = [httpx.Response(200, request=httpx.Request("POST", "https://example.invalid"),
                                        json={"choices": [{"message": message}]})
                         for message in [action("analyze_stacked_wafer"), draft()]]
            with patch.dict(os.environ, AGENT_PROVIDER=provider), patch.object(
                    httpx.AsyncClient, "post", side_effect=responses) as post:
                self.assertEqual(self.post(question="반복 불량 위치").status_code, 200)
            self.assertEqual(post.call_count, 2)
            for call in post.call_args_list:
                payload = call.kwargs["json"]
                self.assertEqual(payload[token_key], cap)
                for raw in (self.body["session_id"], "unit-test-only", "example.csv",
                            "die_x", '"dies"', '"cells"', '"status_counts"'):
                    self.assertNotIn(raw, json.dumps(payload))

    def test_invalid_csv_does_not_issue_a_session(self):
        with patch.object(agent.sessions, "create") as create:
            response = client.post("/api/analyze", files={"file": ("bad.csv", "wafer_id,die_x,die_y,status\nA,2,3,FAIL,0")})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("agent", response.json())
            create.assert_not_called()

    def test_local_stream_progress_and_failed_tool(self):
        with patch.dict(os.environ, AGENT_PROVIDER="local"), \
                patch.object(agent, "completion", return_value=action("rank_wafers_by_yield")), \
                patch.object(agent.yield_tools, "execute", side_effect=RuntimeError("private")):
            response = client.post("/api/agent/investigate?stream=true&progress=true", json=self.body)
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[:2], [{"progress": "waiting"},
                                     {"progress": "running", "tool": "rank_wafers_by_yield", "number": 1}])
        self.assertEqual(set(events[-1]), {"error"})
        self.assertNotIn("private", response.text)
        self.assertFalse(any("step" in e or "report" in e for e in events))

    def test_local_transport_never_falls_back_to_cloud(self):
        with patch.dict(os.environ, AGENT_PROVIDER="local", LOCAL_MODEL="qwen"):
            for error, detail in [(httpx.ConnectError("offline"), "llama-server"), (httpx.ReadTimeout("slow"), "초과")]:
                with patch.object(httpx.AsyncClient, "post", side_effect=error) as post:
                    response = self.post()
                    self.assertEqual(response.status_code, 502)
                    self.assertIn(detail, response.json()["detail"])
                    self.assertEqual(post.call_count, 1)
                    self.assertEqual(post.call_args.args[0], "http://127.0.0.1:8089/v1/chat/completions")
                    self.assertEqual(post.call_args.kwargs["headers"], {})
                    self.assertNotIn("report", response.json())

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
        with patch.object(access.limits, "calls", access.deque([(agent.time.monotonic(), "x")] * 60)):
            self.assertEqual(self.post().status_code, 429)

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
