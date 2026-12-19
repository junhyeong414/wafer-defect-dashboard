import asyncio
import io
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

from backend.main import app

from backend.main import _cors_origins, _make_demo_frame, analyze, analyze_frame


def upload(text: str):
    file = UploadFile(io.BytesIO(text.encode()), filename="example.csv")
    return asyncio.run(analyze(file))


class AnalysisSmokeTests(unittest.TestCase):
    def test_csv_rejects_ambiguous_columns_and_truncated_fields(self):
        for text in ("wafer_id,die_x,die_y,status\nA,99,0,0,PASS",
                     "wafer_id,die_x,die_y,status,status\nA,0,0,PASS,FAIL",
                     "wafer_id,die_x,die_y,status\nA,0,0,PASS\x00FAIL",
                     'wafer_id,die_x,die_y,status\n"A,0,0,PASS'):
            with self.subTest(text=text), self.assertRaises(HTTPException) as err:
                upload(text)
            self.assertEqual(err.exception.status_code, 422)

    def test_csv_with_bom_quoted_comma_and_optional_bin(self):
        result = upload('\ufeffwafer_id,die_x,die_y,status,bin\r\n"001,A",0,1,PASS,0\r\n"001,A",1,1,FAIL')
        self.assertEqual(result["wafer_id"], "001,A")
        self.assertEqual([d["bin"] for d in result["dies"]], [0, None])

    def test_untested_rates_are_missing_and_measured_zero_is_preserved(self):
        result = upload("wafer_id,die_x,die_y,status\nD,0,0,INACTIVE\nC,0,0,PASS\nB,0,0,FAIL")
        off, good, bad = result["wafers"]
        self.assertIsNone(off["kpis"]["yield"])
        self.assertIsNone(off["kpis"]["fail_rate"])
        self.assertEqual(off["patterns"][0]["name"], "Not tested")
        self.assertEqual(good["kpis"]["fail_rate"], 0)
        self.assertEqual(bad["kpis"]["yield"], 0)
        self.assertEqual([z["fail_rate"] for z in good["zones"]], [0, None, None])

    def test_optional_lot_aliases(self):
        for column in ("lotName", "lot_id"):
            data = upload(f"wafer_id,die_x,die_y,status,{column}\nA,0,0,PASS, 001 \nA,1,0,FAIL,\nB,0,0,PASS,  ")
            self.assertEqual([w["lot_id"] for w in data["wafers"]], ["001", None])
        self.assertIsNone(upload("wafer_id,die_x,die_y,status\nlot1-W2,0,0,PASS")["lot_id"])

    def test_conflicting_lots_cannot_merge(self):
        for rows in ("A,0,0,PASS,L1,L2", "A,0,0,PASS,,L1\nA,1,0,FAIL,L2,"):
            with self.assertRaises(HTTPException) as err:
                upload("wafer_id,die_x,die_y,status,lotName,lot_id\n" + rows)
            self.assertEqual(err.exception.status_code, 422)
        data = upload("wafer_id,die_x,die_y,status,lotName,lot_id\nA,0,0,PASS,,L1\nA,1,0,PASS,L1,L1")
        self.assertEqual(data["lot_id"], "L1")

    def test_overlap_csv_yields_and_counts(self) -> None:
        path = Path(__file__).resolve().parents[1] / "sample_data/wafer_overlap.csv"
        result = upload(path.read_text())
        observed = [(w["wafer_id"], w["kpis"]["total_die"], w["kpis"]["fail_die"],
                     w["kpis"]["yield"]) for w in result["wafers"]]
        self.assertEqual(observed, [
            ("A", 9, 4, 55.6), ("B", 8, 3, 62.5), ("C", 7, 2, 71.4), ("D", 2, 2, 0.0),
        ])
        self.assertEqual(sum(len(w["dies"]) for w in result["wafers"]), 30)
        self.assertEqual(sum(w["kpis"]["inactive_die"] for w in result["wafers"]), 4)
        self.assertEqual(sum(w["kpis"]["pass_die"] for w in result["wafers"]), 15)
        self.assertEqual(sum(d["bin"] is None and d["status"] == "FAIL"
                             for w in result["wafers"] for d in w["dies"]), 2)

    def test_missing_coordinates_or_status_are_rejected(self) -> None:
        for row in ("A,,1,FAIL", "A,0,,PASS", "A,0,1,"):
            with self.subTest(row=row), self.assertRaises(HTTPException) as error:
                upload(f"wafer_id,die_x,die_y,status\n{row}")
            self.assertEqual(error.exception.status_code, 422)

    def test_bin_examples(self) -> None:
        root = Path(__file__).resolve().parents[1]
        result = upload((root / "sample_data/wafer_bins.csv").read_text())
        self.assertEqual(len(result["wafers"]), 8)
        self.assertEqual(result["kpis"]["fail_die"], 3)
        self.assertEqual(result["kpis"]["yield"], 40)
        with self.assertRaises(HTTPException) as error:
            upload((root / "tests/invalid-bin.csv").read_text())
        self.assertEqual(error.exception.status_code, 422)

    def test_optional_bins_and_leading_zero_ids(self) -> None:
        result = upload("wafer_id,die_x,die_y,status,bin\n001,110,0,P,0\n001,111,0,F,\n001,112,0,N/A,  \n1,110,0,FAIL,7")
        self.assertEqual([w["wafer_id"] for w in result["wafers"]], ["001", "1"])
        self.assertEqual([d["bin"] for d in result["dies"]], [0, None, None])
        self.assertEqual(result["wafers"][1]["dies"][0]["bin"], 7)
        self.assertEqual(result["kpis"]["yield"], 50)
        self.assertEqual(result["kpis"]["inactive_die"], 1)

    def test_status_only_upload_preserves_analysis(self) -> None:
        frame = _make_demo_frame()
        without_bins = upload(frame.drop(columns="bin").to_csv(index=False))
        for old, new in zip(analyze_frame(frame)["wafers"], without_bins["wafers"], strict=True):
            self.assertTrue(all(die["bin"] is None for die in new["dies"]))
            for field in ("kpis", "patterns", "zones", "status_counts"):
                self.assertEqual(old[field], new[field])

    def test_invalid_bins_give_validation_errors(self) -> None:
        for value in ("banana", "1.3", "inf", "9007199254740992"):
            with self.subTest(value=value), self.assertRaises(HTTPException) as error:
                upload(f"wafer_id,die_x,die_y,status,bin\nW1,0,0,FAIL,{value}")
            self.assertEqual(error.exception.status_code, 422)
            self.assertEqual(error.exception.detail["column"], "bin")

    def test_large_fractional_and_nonfinite_coordinates(self) -> None:
        for value in ("100000.1", "-inf"):
            with self.subTest(value=value), self.assertRaises(HTTPException) as error:
                upload(f"wafer_id,die_x,die_y,status\nW1,0,{value},PASS")
            self.assertEqual(error.exception.status_code, 422)

    def test_oversized_lot_cannot_return_partial_results(self) -> None:
        with self.assertRaises(HTTPException) as error:
            analyze_frame(pd.DataFrame(index=range(500_001)))
        self.assertEqual(error.exception.status_code, 413)

    def test_demo_contains_multiple_wafers_and_kpis(self) -> None:
        result = analyze_frame(_make_demo_frame(), "demo.csv")
        self.assertEqual(len(result["wafers"]), 4)
        self.assertGreater(result["kpis"]["total_die"], 0)
        self.assertIn("patterns", result)
        self.assertIn("zones", result)

    def test_status_aliases_are_normalized(self) -> None:
        frame = pd.DataFrame([
            {"wafer_id": "W1", "die_x": 0, "die_y": 0, "status": "good"},
            {"wafer_id": "W1", "die_x": 1, "die_y": 0, "status": "bad"},
        ])
        result = analyze_frame(frame, "aliases.csv")
        self.assertEqual(result["kpis"]["pass_die"], 1)
        self.assertEqual(result["kpis"]["fail_die"], 1)

    def test_missing_columns_are_rejected(self) -> None:
        with self.assertRaises(HTTPException):
            analyze_frame(pd.DataFrame([{"wafer_id": "W1", "die_x": 0}]), "invalid.csv")

    def test_blank_wafer_id_is_rejected(self) -> None:
        with self.assertRaisesRegex(HTTPException, "wafer_id must not be blank"):
            analyze_frame(pd.DataFrame([{"wafer_id": " ", "die_x": 0, "die_y": 0, "status": "PASS"}]), "blank-id.csv")

    def test_non_integer_coordinates_are_rejected(self) -> None:
        with self.assertRaisesRegex(HTTPException, "Coordinates must be integers"):
            analyze_frame(pd.DataFrame([{"wafer_id": "W1", "die_x": 0.5, "die_y": 0, "status": "PASS"}]), "fractional-coordinate.csv")

    def test_non_numeric_coordinates_are_rejected(self) -> None:
        with self.assertRaisesRegex(HTTPException, "Coordinates must be numeric"):
            analyze_frame(pd.DataFrame([{"wafer_id": "W1", "die_x": "x", "die_y": 0, "status": "PASS"}]), "non-numeric-coordinate.csv")

    def test_duplicate_coordinates_within_wafer_are_rejected(self) -> None:
        frame = pd.DataFrame([
            {"wafer_id": "W1", "die_x": 0, "die_y": 0, "status": "PASS"},
            {"wafer_id": "W1", "die_x": 0, "die_y": 0, "status": "FAIL"},
        ])
        with self.assertRaisesRegex(HTTPException, "Duplicate die coordinates"):
            analyze_frame(frame, "duplicate-coordinate.csv")

    def test_same_coordinate_across_different_wafers_is_allowed(self) -> None:
        frame = pd.DataFrame([
            {"wafer_id": "W1", "die_x": 0, "die_y": 0, "status": "PASS"},
            {"wafer_id": "W2", "die_x": 0, "die_y": 0, "status": "FAIL"},
        ])
        result = analyze_frame(frame, "multi-wafer.csv")
        self.assertEqual(len(result["wafers"]), 2)

    def test_request_bounds_and_cors(self):
        client = TestClient(app)
        for path, length in (("/api/analyze", 22 * 1024**2), ("/api/agent/investigate", 1024**2 + 1)):
            self.assertEqual(client.post(path, headers={"Content-Length": str(length)}).status_code, 413)
        for origin, status in (("http://localhost:5173", 200), ("https://unknown.invalid", 400)):
            preflight = client.options("/api/agent/investigate?stream=true", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type"})
            self.assertEqual(preflight.status_code, status)

    def test_cors_origins_support_multiple_deployed_hosts(self) -> None:
        with patch.dict(os.environ, {"FRONTEND_ORIGINS": " https://app.example.com/ ,https://preview.example.com "}):
            self.assertEqual(_cors_origins(), ["https://app.example.com", "https://preview.example.com"])


if __name__ == "__main__":
    unittest.main()
