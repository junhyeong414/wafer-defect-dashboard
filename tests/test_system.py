"""Cross-language verification and opt-in real local inference checks."""
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from backend import agent, yield_tools as tools
from backend.main import analyze_frame, app

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_data"
FINAL = "수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘."
LOWEST = "수율이 가장 낮은 웨이퍼를 찾아줘."
BIN_SPATIAL = "최저 수율 웨이퍼를 찾아서 Bin과 공간 패턴을 분석해 줘."
BROAD = "가장 수율이 낮은 웨이퍼를 종합 조사하고 엔지니어가 확인해야 할 항목을 정리해 줘."
CURRENT = "현재 웨이퍼의 주요 불량 Bin과 공간적 불량 패턴을 분석해 줘."
SUMMARY = "현재 웨이퍼의 PASS, FAIL, 수율을 요약하고 사분면별 불량을 분석해 줘."


def counts(row):
    return row["tested"], row["pass"], row["fail"], row.get("fail_rate", row.get("failRate"))


class IntegrationTests(unittest.TestCase):
    def test_wm811k_reference(self):
        path = SAMPLES / "wm811k_sample.csv"
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        self.assertNotIn("bin", frame.columns)
        with patch.dict(os.environ, AGENT_PROVIDER="local"):
            payload = TestClient(app).post("/api/analyze", files={"file": (path.name, path.read_bytes())}).json()
        self.assertEqual(payload["source"], path.name)
        wafers = payload["wafers"]
        expected = [
            ("lot1-W1", "none", 1595, 88, 477, 94.8),
            ("lot2-W20", "Center", 2145, 315, 614, 87.2),
            ("lot5-W1", "Edge-Ring", 2125, 335, 614, 86.4),
            ("lot6-W10", "Scratch", 2254, 206, 614, 91.6),
        ]
        self.assertEqual(len(wafers), 4)
        for w, (wid, label, good, bad, off, pct) in zip(wafers, expected):
            self.assertEqual(w["wafer_id"], wid)
            self.assertEqual(w["lot_id"], frame.loc[frame.wafer_id == wid, "lotName"].iloc[0])
            self.assertEqual(frame[frame.wafer_id == wid].failureType.unique().tolist(), [label])
            d = tools.get_wafer_summary(w)
            self.assertEqual((d["pass"], d["fail"], d["inactive"], d["yield_pct"]), (good, bad, off, pct))
            self.assertEqual(tools.analyze_bin_pareto(w)["unassigned"], bad)
            self.assertEqual(w["patterns"][0]["name"], "Edge ring")  # Rule signal, not a ground-truth classifier.
        self.assertEqual(len(tools.analyze_stacked_wafer(wafers)["repeated"]), 136)

    def test_typescript_python_parity(self):
        for filename in ("wafer_overlap", "wafer_bins", "wafer_demo", "wm811k_sample", "wafer_lots_synthetic"):
            with self.subTest(filename=filename):
                ws = analyze_frame(pd.read_csv(SAMPLES / (filename + ".csv"), dtype=str, keep_default_na=False))["wafers"]
                raw = subprocess.run(["node", "tests/agent_reference.mjs"], input=json.dumps(ws), text=True,
                                     cwd=ROOT, capture_output=True, check=True, timeout=30).stdout
                ref = json.loads(raw)
                ranks = tools.rank_wafers_by_yield(ws)
                self.assertEqual([w["wafer_id"] for w in ref["yields"]],
                                 [w["wafer_id"] for w in ranks["ranked"]] + ranks["untested"])
                for y, r in zip(ref["yields"], ranks["ranked"]):
                    self.assertEqual(round(y["yieldPct"], 1), r["yield_pct"])
                for w, b, q in zip(ws, ref["bins"], ref["quadrants"]):
                    bins = tools.analyze_bin_pareto(w)
                    self.assertEqual([(r["bin"], r["fail"], r["cumulative_pct"]) for r in bins["rows"]],
                                     [(r["bin"], r["fail"], r["cumulativePct"]) for r in b["rows"]])
                    quadrants = tools.analyze_quadrants(w)
                    self.assertEqual(quadrants["center"], q["center"])
                    self.assertEqual(list(map(counts, quadrants["rows"])), list(map(counts, q["rows"])))
                stack = tools.analyze_stacked_wafer(ws)
                self.assertEqual(stack["layout_mismatch"], ref["stacked"]["layoutMismatch"])
                self.assertEqual(stack["lots"], ref["stacked"]["lots"])
                self.assertEqual(stack["mixed_lots"], ref["stacked"]["mixedLots"])
                self.assertEqual(stack["unknown_lot_count"], ref["stacked"]["unknownLotCount"])
                for group in ("cells", "repeated"):
                    def points(cells):
                        return [(d["x"], d["y"], counts(d)) for d in cells]
                    self.assertEqual(points(stack[group]), points(ref["stacked"][group]))


@unittest.skipUnless(os.getenv("RUN_LOCAL_LLM") == "1", "requires local llama-server")
class LiveAgentTests(unittest.TestCase):
    def run_question(self, file, question, current, expected, required):
        client = TestClient(app)
        path = SAMPLES / file
        payload = client.post("/api/analyze", files={"file": (file, path.read_bytes())}).json()
        request = {"question": question, "wafer_id": current, "session_id": payload["agent"]["session_id"]}
        # Observe both boundaries without substituting any model output or calculation.
        requested, executed = [], []
        model_trace = []
        complete, execute = agent.completion, tools.execute

        async def observe_model(messages, **kwargs):
            received = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
            self.assertEqual(agent.status()["provider"], "local")
            refs = [v["ref"] for v in received]
            entry = {
                "prior_results": refs,
                "lowest": next((v["lowest"] for v in received if "lowest" in v), None),
            }
            if "response_format" in kwargs:
                evidence = json.loads(messages[-1]["content"])["evidence"]
                entry["report_refs"] = [v["ref"] for v in evidence]
                self.assertEqual([v["tool"] for v in evidence], [name for name, _ in executed])
            elif messages[-1]["content"].startswith("Completed evidence: "):
                brief, _ = json.JSONDecoder().raw_decode(messages[-1]["content"][len("Completed evidence: "):])
                entry["compact_tools"] = [v["name"] for v in brief]
                self.assertEqual(entry["compact_tools"], [name for name, _ in executed])
            model_trace.append(entry)
            try:
                result = await complete(messages, **kwargs)
            except agent.OutputLimit:
                entry["error"] = "output_limit"
                raise
            entry.update({
                "calls": [(c["function"]["name"], json.loads(c["function"]["arguments"]))
                          for c in result.get("tool_calls") or []],
                "report": "response_format" in kwargs,
            })
            for call in result.get("tool_calls") or []:
                fn = call["function"]
                if fn["name"] != "submit_investigation":
                    requested.append((fn["name"], json.loads(fn["arguments"])))
            return result

        def observe_tool(wafers, name, args):
            executed.append((name, args))
            return execute(wafers, name, args)

        with patch.object(agent, "completion", observe_model), patch.object(tools, "execute", observe_tool):
            res = client.post("/api/agent/investigate?stream=true&progress=true", json=request)
        self.assertEqual(res.status_code, 200)
        events = [json.loads(line) for line in res.text.splitlines()]
        steps = [e["step"] for e in events if "step" in e]
        print(file, question, json.dumps(model_trace, ensure_ascii=False), flush=True)
        self.assertEqual([e["tool"] for e in events if e.get("progress") == "running"],
                         [name for name, _ in executed])
        self.assertIn("report", events[-1], events[-1].get("error"))
        self.assertTrue(model_trace[-1]["report"])
        self.assertEqual(events[-2], {"progress": "reporting"})
        report = events[-1]["report"]
        print(report["findings"], flush=True)
        self.assertEqual(requested, executed)
        self.assertEqual(steps, events[-1]["steps"])
        self.assertEqual(executed, [(s["name"], {"wafer_id": s["wafer_id"]} if s["wafer_id"] else {}) for s in steps])
        self.assertEqual([s["name"] for s in steps],
                         [e["tool"] for e in sorted(report["evidence"], key=lambda e: e["reference"])])
        self.assertCountEqual([s["name"] for s in steps], required)
        self.assertEqual(report["target"], expected)
        self.assertTrue(all(s["wafer_id"] in (expected, None) for s in steps))
        self.assertTrue(report["hypotheses"] and report["checks"])
        self.assertIn("원인 확인 불가", report["limits"])
        self.assertNotRegex(str(report), "Continuity|IDDQ|Fmax|원인 확정")
        by_name = {s["name"]: s["data"] for s in steps}
        wafer = next(w for w in payload["wafers"] if w["wafer_id"] == expected)
        if question in (LOWEST, BIN_SPATIAL, BROAD, FINAL):
            top = by_name["rank_wafers_by_yield"]["ranked"][0]
            self.assertEqual(top, tools.get_wafer_summary(wafer))
            self.assertEqual((top["wafer_id"], top["yield_pct"], top["fail_rate"], top["fail"]),
                             ("lot5-W1", 86.4, 13.6, 335))
        if question in (BIN_SPATIAL, BROAD, FINAL):
            self.assertEqual(executed[0], ("rank_wafers_by_yield", {}))
            feedback = next(t for t in model_trace if 1 in t["prior_results"])
            self.assertEqual(feedback["lowest"], expected)
            self.assertTrue(any(t.get("calls") and (1 in t["prior_results"] or
                                "rank_wafers_by_yield" in t.get("compact_tools", [])) for t in model_trace))
        if question in (CURRENT, FINAL, BIN_SPATIAL, BROAD):
            bins = by_name["analyze_bin_pareto"]
            self.assertEqual(by_name["analyze_spatial_patterns"]["rule_signals"][:3], wafer["patterns"])
            self.assertIn("실제 검사 항목 확인 불가", str(report))
            self.assertIn("AI 확률 아님", str(report))
        if question == CURRENT:
            self.assertEqual([(r["bin"], r["fail"]) for r in bins["rows"]], [(7, 2), (0, 1), (None, 1)])
            self.assertEqual([(r["name"], r["score"]) for r in wafer["patterns"][:2]],
                             [("Localized cluster", 99), ("Center cluster", 25)])
        if question == SUMMARY:
            self.assertEqual(by_name["get_wafer_summary"], tools.get_wafer_summary(wafer))
            self.assertEqual([(r["pass"], r["fail"]) for r in by_name["analyze_quadrants"]["rows"]],
                             [(2, 2), (1, 1), (1, 0), (1, 1)])
        if question == BIN_SPATIAL:
            self.assertEqual(bins["unassigned"], 335)
        if question in (FINAL, BROAD):
            self.assertTrue(any(item["lowest"] == expected for item in model_trace))
            self.assertEqual(executed[0][0], "rank_wafers_by_yield")
            self.assertEqual(bins["unassigned"], 335)
            self.assertEqual(by_name["analyze_stacked_wafer"]["repeat_count"], 136)
            self.assertIn("Lot 혼합", str(report["summary"]))
            self.assertIn("좌표 배치 불일치", str(report["summary"]))

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_1_lowest(self):
        self.run_question("wm811k_sample.csv", LOWEST, "lot1-W1", "lot5-W1", ["rank_wafers_by_yield"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_lowest_bin_spatial(self):
        self.run_question("wm811k_sample.csv", BIN_SPATIAL, "lot1-W1", "lot5-W1",
                          ["rank_wafers_by_yield", "analyze_bin_pareto", "analyze_spatial_patterns"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_comprehensive_inverted_word_order(self):
        self.run_question("wm811k_sample.csv", BROAD, "lot1-W1", "lot5-W1",
                          ["rank_wafers_by_yield", "analyze_bin_pareto", "analyze_spatial_patterns", "analyze_stacked_wafer"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_2_current(self):
        self.run_question("wafer_overlap.csv", CURRENT, "A", "A", ["analyze_bin_pareto", "analyze_spatial_patterns"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_summary_and_quadrants(self):
        self.run_question("wafer_overlap.csv", SUMMARY, "A", "A", ["get_wafer_summary", "analyze_quadrants"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_3_final(self):
        self.run_question("wm811k_sample.csv", FINAL, "lot1-W1", "lot5-W1",
                          ["rank_wafers_by_yield", "analyze_bin_pareto", "analyze_spatial_patterns", "analyze_stacked_wafer"])

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_4_final_with_selected_lot(self):
        client = TestClient(app)
        path = SAMPLES / "wafer_lots_synthetic.csv"
        payload = client.post("/api/analyze", files={"file": (path.name, path.read_bytes())}).json()
        ids = [w["wafer_id"] for w in payload["wafers"] if w["lot_id"] == "001"]
        self.assertEqual(ids, ["A", "B"])
        response = client.post("/api/agent/investigate", json={
            "question": FINAL, "wafer_id": "C", "wafer_ids": ids, "session_id": payload["agent"]["session_id"]})
        self.assertEqual(response.status_code, 200, response.text[:150])
        data = response.json()
        steps = data["steps"]
        print("Lot 001", [(s["name"], s["wafer_id"], s["scope"]) for s in steps], flush=True)
        self.assertEqual(data["report"]["target"], "B")
        self.assertEqual(steps[0]["data"]["lowest"], "B")
        self.assertTrue(all(set(s["wafer_ids"]) <= set(ids) for s in steps))
        self.assertTrue(all(s["wafer_id"] in ("B", None) for s in steps))
        by_name = {s["name"]: s["data"] for s in steps}
        self.assertEqual(by_name["analyze_bin_pareto"]["rows"][0]["bin"], 7)
        self.assertIn("analyze_spatial_patterns", by_name)
        stack = by_name["analyze_stacked_wafer"]
        self.assertEqual(stack["lots"], [{"lot_id": "001", "count": 2}])
        self.assertEqual(stack["repeated"], [{"x": 0, "y": 0, "pass": 0, "fail": 2, "tested": 2, "fail_rate": 100}])
        self.assertIn("중첩 범위 · 선택 2 / 5장", str(data["report"]["summary"]))

    @patch.dict(os.environ, AGENT_PROVIDER="local")
    def test_real_single_and_multi(self):
        client = TestClient(app)
        path = SAMPLES / "wafer_overlap.csv"
        session = client.post("/api/analyze", files={"file": (path.name, path.read_bytes())}).json()["agent"]
        for q, target, required in [
            ("이 웨이퍼에서 가장 많이 발생한 불량 Bin을 분석해 줘.", "A", {"analyze_bin_pareto"}),
            (FINAL, "D", {"rank_wafers_by_yield", "analyze_bin_pareto", "analyze_spatial_patterns", "analyze_stacked_wafer"}),
        ]:
            r = client.post("/api/agent/investigate", json={"question": q, "wafer_id": "A", "session_id": session["session_id"]})
            self.assertEqual(r.status_code, 200, r.text[:300])
            data = r.json()
            self.assertEqual(data["report"]["target"], target)
            self.assertTrue(required <= {s["name"] for s in data["steps"]})
            self.assertTrue(all(s["wafer_id"] in (target, None) for s in data["steps"]))
            self.assertIn("확인 불가", data["report"]["limits"])
