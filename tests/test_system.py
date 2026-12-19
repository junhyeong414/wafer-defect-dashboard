"""Cross-language verification and opt-in real local inference checks."""
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from backend import yield_tools as tools
from backend.main import analyze_frame, app

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_data"
FINAL = "수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘."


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
            self.assertEqual(frame[frame.wafer_id == wid].failureType.unique().tolist(), [label])
            d = tools.get_wafer_summary(w)
            self.assertEqual((d["pass"], d["fail"], d["inactive"], d["yield_pct"]), (good, bad, off, pct))
            self.assertEqual(tools.analyze_bin_pareto(w)["unassigned"], bad)
            self.assertEqual(w["patterns"][0]["name"], "Edge ring")  # Rule signal, not a ground-truth classifier.
        self.assertEqual(len(tools.analyze_stacked_wafer(wafers)["repeated"]), 136)

    def test_typescript_python_parity(self):
        for filename in ("wafer_overlap", "wafer_bins", "wafer_demo", "wm811k_sample"):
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
                for group in ("cells", "repeated"):
                    def points(cells):
                        return [(d["x"], d["y"], counts(d)) for d in cells]
                    self.assertEqual(points(stack[group]), points(ref["stacked"][group]))


@unittest.skipUnless(os.getenv("RUN_LOCAL_LLM") == "1", "requires local llama-server")
class LiveAgentTests(unittest.TestCase):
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
