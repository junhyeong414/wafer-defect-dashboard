import json
from pathlib import Path
import unittest
import pandas as pd

from backend import yield_tools as tools
from backend.main import analyze_frame


def fixture():
    frame = pd.read_csv(Path(__file__).resolve().parents[1] / "sample_data/wafer_overlap.csv", dtype=str, keep_default_na=False)
    return analyze_frame(frame)["wafers"]


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.ws = fixture()
        self.a = self.ws[0]

    def test_summary(self):
        self.assertEqual(tools.get_wafer_summary(self.a), {"wafer_id": "A", "pass": 5, "fail": 4, "inactive": 0,
                                                        "tested": 9, "yield_pct": 55.6, "fail_rate": 44.4})

    def test_rank_and_inactive(self):
        frame = pd.DataFrame([dict(wafer_id="off", die_x=0, die_y=1, status="INACTIVE")])
        off = analyze_frame(frame)["wafers"][0]
        ranks = tools.rank_wafers_by_yield(self.ws + [off])
        self.assertEqual([w["wafer_id"] for w in ranks["ranked"]], ["D", "A", "B", "C"])
        self.assertEqual(ranks["lowest"], "D")
        self.assertEqual(ranks["untested"], ["off"])
        self.assertIsNone(tools.rank_wafers_by_yield([off])["lowest"])
        self.assertIsNone(tools.analyze_quadrants(off)["center"])

    def test_bin_missing_and_zero(self):
        rows = tools.analyze_bin_pareto(self.a)["rows"]
        self.assertEqual([(r["bin"], r["fail"], r["share_pct"], r["cumulative_pct"]) for r in rows],
                         [(7, 2, 50, 50), (0, 1, 25, 75), (None, 1, 25, 100)])

    def test_rule_signals(self):
        signals = tools.analyze_spatial_patterns(self.a)["rule_signals"]
        self.assertEqual(signals[:3], self.a["patterns"])
        self.assertEqual({r["name"] for r in signals}, {"Edge ring", "Center cluster", "Scratch / line", "Localized cluster"})

    def test_stack(self):
        stack = tools.analyze_stacked_wafer(self.ws)
        self.assertEqual(stack["lots"], [{"lot_id": None, "count": 4}])
        self.assertFalse(stack["mixed_lots"])
        self.assertTrue(stack["layout_mismatch"])
        self.assertEqual([(r["x"], r["y"], r["tested"], r["fail"]) for r in stack["repeated"]],
                         [(0, 0, 4, 3), (-1, 0, 2, 2), (0, -1, 3, 2), (0, 1, 2, 2)])
        self.assertEqual(stack["repeated"][0]["fail_rate"], 75)
        self.assertFalse(tools.analyze_stacked_wafer(self.ws[:2])["layout_mismatch"])

    def test_lot_and_layout_are_independent(self):
        ws = [dict(w, lot_id="L") for w in self.ws]
        for same_grid in (True, False):
            for same_lot in (True, False):
                pair = [ws[0], dict(ws[1 if same_grid else 2], lot_id="L" if same_lot else "M")]
                stack = tools.analyze_stacked_wafer(pair)
                self.assertEqual(stack["mixed_lots"], not same_lot)
                self.assertEqual(stack["layout_mismatch"], not same_grid)
                self.assertEqual(stack["unknown_lot_count"], 0)
                self.assertEqual(len(stack["lots"]), 1 if same_lot else 2)

    def test_all_pass_and_inactive(self):
        frame = pd.DataFrame([dict(wafer_id=s, die_x=0, die_y=0, status=s) for s in ["PASS", "INACTIVE"]])
        wafers = analyze_frame(frame)["wafers"]
        self.assertEqual([tools.get_wafer_summary(w)["yield_pct"] for w in wafers], [100, None])
        self.assertEqual(tools.rank_wafers_by_yield(wafers)["untested"], ["INACTIVE"])
        self.assertEqual(tools.analyze_stacked_wafer(wafers)["cells"][0]["tested"], 1)
        for w in wafers:
            self.assertFalse(tools.analyze_bin_pareto(w)["rows"])
            self.assertEqual(tools.analyze_spatial_patterns(w)["rule_signals"][0]["score"], 0)

    def test_quadrants(self):
        q = tools.analyze_quadrants(self.a)
        self.assertEqual([(r["tested"], r["fail"]) for r in q["rows"]], [(4, 2), (2, 1), (1, 0), (2, 1)])
        self.assertEqual(q["highest_rate"], ["Q1", "Q2", "Q4"])

    def test_allowed_tools_only(self):
        ws = {w["wafer_id"]: w for w in self.ws}
        self.assertEqual(len(tools.schemas()), 6)
        for name in [*tools.LOT, *tools.SINGLE]:
            args = {} if name in tools.LOT else {"wafer_id": "A"}
            result = tools.execute(ws, name, args)
            self.assertNotIn('"dies"', json.dumps(result))
            self.assertNotIn('"cells"', json.dumps(result))
        for name, args in [("other", {}), ("get_wafer_summary", {"wafer_id": "Z"}),
                           ("rank_wafers_by_yield", {"code": ""})]:
            with self.assertRaises(ValueError):
                tools.execute(ws, name, args)
