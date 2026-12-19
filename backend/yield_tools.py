"""Deterministic calculations on validated wafers. Percent fields use 0..100, None if untested."""
from collections import Counter
from itertools import islice


def get_wafer_summary(wafer):
    k = wafer["kpis"]
    return {"wafer_id": wafer["wafer_id"], "tested": k["total_die"], "pass": k["pass_die"],
            "fail": k["fail_die"], "inactive": k["inactive_die"],
            "yield_pct": k["yield"] if k["total_die"] else None,
            "fail_rate": k["fail_rate"] if k["total_die"] else None}


def rank_wafers_by_yield(wafers):
    rows = [get_wafer_summary(w) for w in wafers]
    tested = sorted((r for r in rows if r["tested"]), key=lambda r: r["pass"] / r["tested"])
    return {"ranked": tested, "lowest": tested[0]["wafer_id"] if tested else None,
            "untested": [r["wafer_id"] for r in rows if not r["tested"]]}


def analyze_bin_pareto(wafer):
    counts = Counter(d["bin"] for d in wafer["dies"] if d["status"] == "FAIL")
    total = sum(counts.values())
    rows, cumulative = [], 0
    for code, count in sorted(counts.items(), key=lambda x: (-x[1], x[0] is None, x[0])):
        cumulative += count
        rows.append({"bin": code, "fail": count, "share_pct": count / total * 100,
                     "cumulative_pct": cumulative / total * 100})
    return {"failures": total, "unassigned": counts[None], "rows": rows}


def analyze_spatial_patterns(wafer):
    return {"rule_signals": wafer.get("rule_signals", wafer["patterns"]), "zones": wafer["zones"]}


def _rates(row):
    tested = row["pass"] + row["fail"]
    return {**row, "tested": tested, "fail_rate": row["fail"] / tested * 100 if tested else None}


def analyze_stacked_wafer(wafers):
    lots = Counter(w.get("lot_id") or None for w in wafers)
    grid = {}
    mismatch = False
    for wafer in wafers:
        if len(wafer["dies"]) != len(wafers[0]["dies"]):
            mismatch = True
        for d in wafer["dies"]:
            key = d["x"], d["y"]
            if key not in grid:
                grid[key] = {"x": key[0], "y": key[1], "pass": 0, "fail": 0}
            if d["status"] != "INACTIVE":
                grid[key][d["status"].lower()] += 1
    if wafers and len(grid) != len(wafers[0]["dies"]):
        mismatch = True
    cells = [_rates(row) for row in grid.values()]
    repeated = sorted((r for r in cells if r["fail"] >= 2), key=lambda r: (-r["fail"], r["x"], r["y"]))
    return {"layout_mismatch": mismatch, "cells": cells, "repeated": repeated,
            "lots": [{"lot_id": lot, "count": count} for lot, count in lots.items()],
            "mixed_lots": len(lots.keys() - {None}) > 1, "unknown_lot_count": lots[None]}


def analyze_quadrants(wafer):
    active = [d for d in wafer["dies"] if d["status"] != "INACTIVE"]
    groups = [{"id": name, "pass": 0, "fail": 0} for name in ("Q1", "Q2", "Q3", "Q4")]
    center = None
    if active:
        center = {axis: sum(d[axis] for d in active) / len(active) for axis in ("x", "y")}
        for d in active:
            up, right = d["y"] >= center["y"], d["x"] >= center["x"]
            index = (0 if right else 1) if up else (3 if right else 2)
            groups[index][d["status"].lower()] += 1
    rows = [_rates(r) for r in groups]
    peak = max((r["fail_rate"] for r in rows if r["fail"]), default=None)
    return {"center": center, "rows": rows,
            "highest_rate": [r["id"] for r in rows if peak is not None and r["fail_rate"] == peak]}


SINGLE = {
    "get_wafer_summary": (get_wafer_summary, "PASS FAIL INACTIVE counts and yield for one wafer"),
    "analyze_bin_pareto": (analyze_bin_pareto, "Most frequent FAIL bins, shares and cumulative Pareto"),
    "analyze_spatial_patterns": (analyze_spatial_patterns, "웨이퍼의 불량 패턴 분석, 공간적 불량 특징. Spatial patterns: edge, center, scratch or localized defects"),
    "analyze_quadrants": (analyze_quadrants, "Q1-Q4 quadrant fail rates and counts"),
}
LOT = {
    "rank_wafers_by_yield": (rank_wafers_by_yield, "수율 순위 비교 및 최저 수율 탐색. Only for comparing yields across wafers"),
    "analyze_stacked_wafer": (analyze_stacked_wafer, "Repeated FAIL positions across selected wafers at identical X,Y"),
}


def schemas():
    return [{"type": "function", "function": {"name": name, "description": desc, "strict": True,
            "parameters": {"type": "object", "additionalProperties": False,
                           "properties": {"wafer_id": {"type": "string"}} if name in SINGLE else {},
                           "required": ["wafer_id"] if name in SINGLE else []}}}
            for name, (_, desc) in {**LOT, **SINGLE}.items()]


def execute(wafers, name, args):
    """Keep full results local. Bound the summary passed to a model and the UI."""
    if not isinstance(args, dict):
        raise ValueError("인수는 객체여야 합니다.")
    if name in SINGLE and set(args) == {"wafer_id"}:
        target = args["wafer_id"]
        if not isinstance(target, str) or target not in wafers:
            raise ValueError("현재 파일에 없는 웨이퍼입니다.")
        data = SINGLE[name][0](wafers[target])
        if name == "analyze_bin_pareto":
            data["bin_count"] = len(data["rows"])
            data["rows"] = data["rows"][:8]
        ids = [target]
    elif name in LOT and not args:
        data = LOT[name][0](list(wafers.values()))
        if name == "analyze_stacked_wafer":
            data["coordinate_count"] = len(data.pop("cells"))
            data["repeat_count"] = len(data["repeated"])
            data["repeated"] = data["repeated"][:8]
            ids = list(islice(wafers, 8))
        else:
            for field in ("ranked", "untested"):
                data[field + "_count"] = len(data[field])
                data[field] = data[field][:8]
            ids = [r["wafer_id"] for r in data["ranked"]]
    else:
        raise ValueError("허용되지 않은 도구 또는 인수입니다.")
    # Reuse the dashboard counts to distinguish no failures from no inspections.
    population = [wafers[target]] if name in SINGLE else wafers.values()
    return {"name": name, "wafer_id": args.get("wafer_id"), "wafer_ids": ids,
            "tested": sum(w["kpis"]["total_die"] for w in population),
            "fail": sum(w["kpis"]["fail_die"] for w in population),
            "wafer_count": 1 if name in SINGLE else len(wafers), "data": data}
