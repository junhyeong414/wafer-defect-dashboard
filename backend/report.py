"""Render a model-authored evidence order and investigation checklist using verified facts only."""


def pct(x):
    return "미검사" if x is None else f"{x:.1f}%"


def kpi(r):
    if not r["tested"]:
        return f"미검사 · INACTIVE {r['inactive']}"
    return (f"수율 {pct(r['yield_pct'])} · 검사 {r['tested']} · PASS {r['pass']} · FAIL {r['fail']} "
            f"· 불량률 {pct(r['fail_rate'])} · INACTIVE {r['inactive']}")


def facts(step):
    d = step["data"]
    name = step["name"]
    if name == "get_wafer_summary":
        return [kpi(d)]
    if name == "rank_wafers_by_yield":
        lines = [f"{r['wafer_id']} · {kpi(r)}" for r in d["ranked"]]
        if lines:
            lines[0] = "최저 수율 · " + lines[0]
        if d["ranked_count"] > len(lines):
            lines.append(f"검사 웨이퍼 {d['ranked_count']}장 중 낮은 순으로 일부 표시")
        if d["untested_count"]:
            lines.append(f"미검사 {d['untested_count']}장 · 순위 제외 · " + ", ".join(d["untested"]))
        return lines
    if name == "analyze_bin_pareto":
        lines = []
        for r in d["rows"]:
            label = "Unassigned" if r["bin"] is None else f"Bin {r['bin']}"
            lines.append(f"{label} · FAIL {r['fail']}/{d['failures']} · {pct(r['share_pct'])} · 누적 {pct(r['cumulative_pct'])}")
        if d["unassigned"]:
            lines.append(f"Bin 미지정 {d['unassigned']}개 · 검사 유형 확인 불가")
        if d["bin_count"] > len(d["rows"]):
            lines.append(f"전체 {d['bin_count']}개 그룹 중 상위 {len(d['rows'])}개 표시")
        return lines or ["FAIL 없음 · 불량 Bin 없음"]
    if name == "analyze_spatial_patterns":
        return [f"{r['name']} · 규칙 점수 {r['score']}/100 (AI 확률 아님)"
                for r in d["rule_signals"] if r["score"]] or ["양의 규칙 신호 없음"]
    if name == "analyze_quadrants":
        return [f"{r['id']} · FAIL {r['fail']}/{r['tested']} · {pct(r['fail_rate'])}"
                + (" · 최고 불량률" if r["id"] in d["highest_rate"] else "") for r in d["rows"]]
    lines = [f"같은 좌표에서 두 번 이상 FAIL · {d['repeat_count']}곳 (상위 {len(d['repeated'])}곳 표시)"]
    if d["layout_mismatch"]:
        lines.append("좌표 배치 불일치 · 원점, 방향, Die 간격 확인 필요")
    return lines + [f"({r['x']}, {r['y']}) · FAIL {r['fail']}/{r['tested']}장 · {pct(r['fail_rate'])}"
                    for r in d["repeated"]]


def observations(step):
    lines = facts(step)
    # Four quadrants and four rule scores fit without losing Q4 or the last rule.
    if step["name"] in ("analyze_quadrants", "analyze_spatial_patterns"):
        return lines
    return lines[:3]


def finding(step, lines):
    d = step["data"]
    if step["name"] == "analyze_stacked_wafer" and d["repeated"]:
        return lines[0] + " · " + lines[-len(d["repeated"])] + (" · 배치 불일치" if d["layout_mismatch"] else "")
    if step["name"] == "analyze_bin_pareto" and d["rows"]:
        return " / ".join(lines[i] for i, r in enumerate(d["rows"]) if r["fail"] == d["rows"][0]["fail"])
    if step["name"] == "analyze_quadrants" and d["highest_rate"]:
        return " / ".join(line for line in lines if "최고 불량률" in line)
    return lines[0]


# Closed vocabulary of engineering checks. The model selects and prioritizes checks
# against individual evidence references. Numerical claims never come from generated prose.
CHECKS = {
    "bin": ("검사 항목별 차이 또는 판정 조건의 영향", "Bin 코드표와 검사 프로그램 버전을 대조하고 해당 항목의 측정값과 판정 한계를 확인하세요."),
    "metrology": ("공간별 공정 편차 가능성", "동일 좌표의 두께·CD 등 공정 계측 맵을 확보해 정상 웨이퍼와 비교하세요."),
    "history": ("공통 공정 경로 또는 장비 이력의 영향", "Lot 이동 기록과 장비·챔버 이력을 확보해 정상군과 불량군의 공통 경로를 비교하세요."),
    "retest": ("접촉 또는 검사 재현성 문제 가능성", "같은 좌표를 재검사하고 프로브 접촉 이력 및 테스트 사이트별 결과를 비교하세요."),
    "registration": ("좌표 정렬 또는 배치 차이의 영향", "노치 방향, 원점과 Die 간격을 대조한 뒤 반복 위치를 다시 확인하세요."),
    "efa": ("전기적 이상과 물리적 결함의 연관 가능성", "재현되는 불량과 정상 대조 Die를 확보해 EFA를 진행하고 필요하면 PFA를 검토하세요."),
    "sampling": ("검사 표본 구성의 영향", "미검사 위치와 검사 수를 대조하고 같은 제품·검사 조건의 비교군을 확보하세요."),
}


def compose(session, steps, draft):
    order = draft.get("evidence_order")
    checks = draft.get("checks")
    if (not isinstance(order, list) or any(type(i) is not int or not 1 <= i <= len(steps) for i in order)
            or not order or not isinstance(checks, list) or not checks
            or any(not isinstance(c, str) or c not in CHECKS for c in checks)):
        raise ValueError("Invalid evidence or check")
    priority = list(dict.fromkeys(order + list(range(1, len(steps) + 1))))
    selected = list(dict.fromkeys(checks))
    ranks = next((s["data"] for s in steps if s["name"] == "rank_wafers_by_yield"), None)
    # Comparing a selected wafer with the lot need not make the lowest wafer the subject.
    target = next((s["wafer_id"] for s in steps if s["wafer_id"]), None)
    if not target and ranks:
        target = ranks["lowest"]
    summary = ["조사 대상 · " + (target or f"전체 {len(session.wafers)}장")]
    if target:
        summary.append(kpi_for_target(steps, target))
    findings, evidence = [], []
    for i in priority:
        s = steps[i - 1]
        scope = s["wafer_id"] or f"전체 {s['wafer_count']}장"
        lines = facts(s)
        findings.append(f"[{i}] {scope} · {finding(s, lines)}")
        evidence.append({"reference": i, "scope": scope, "tool": s["name"], "lines": lines})
    if any(s["name"] == "analyze_spatial_patterns" for s in steps):
        summary.append("규칙 신호는 공간 분포를 요약하며 원본 패턴 라벨과 다를 수 있습니다.")
    if any(s["name"] == "analyze_stacked_wafer" and s["data"]["layout_mismatch"] for s in steps):
        summary.append("배치가 다른 웨이퍼를 X,Y로만 겹쳤습니다. 물리적 위치 일치 여부는 확인 불가합니다.")
    return {"target": target, "source": ("DEMO MODE · " if session.demo else "CSV · ") + session.source,
            "summary": [s for s in summary if s], "findings": findings, "evidence": evidence,
            "hypotheses": [CHECKS[c][0] for c in selected],
            "checks": [CHECKS[c][1] for c in selected],
            "limits": "원인 확인 불가 · 장비·챔버 이력, 공정 조건, 실제 검사 항목과 측정값은 현재 분석에 포함되지 않습니다."}


def kpi_for_target(steps, target):
    for step in steps:
        if step["name"] == "rank_wafers_by_yield":
            for row in step["data"]["ranked"]:
                if row["wafer_id"] == target:
                    return kpi(row)
        if step["name"] == "get_wafer_summary" and step["wafer_id"] == target:
            return kpi(step["data"])
    return ""
