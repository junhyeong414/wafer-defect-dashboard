# Windows 로컬 Qwen 검증 기록

2026-12-20 KST · 기존 저장소의 5dced64 기반 로컬 브랜치 `codex/wafer-local-qwen`. 실행 방법은 [설치와 실행](local-agent.md)을 참고하세요.

## 환경과 결과

- Windows x64에서 Codex가 실행한 PowerShell 5.1, Python 3.12.14, Node 26.14.0, pnpm 11.25.0. 일반 Windows PATH로 재실행했고 별도 임시 설치에서는 uv가 Python 3.12.16 가상환경을 생성했습니다.
- llama.cpp b13504-53e4a1aa6, CPU, Qwen3-4B-Instruct-2507 Q4_K_M, 별칭 qwen, 컨텍스트 8192, 슬롯 1. Qwen 8089, FastAPI 8000, 프론트엔드 5173 모두 127.0.0.1에 바인딩됐습니다. 프록시 경유 상태 응답은 local, qwen, enabled=true, access_required=false였습니다.
- 새 가상환경, 27개 Python 패키지, 프론트엔드 359개 패키지, ZIP 다운로드 및 추출을 임시 폴더에서 검증했습니다. 모델은 기존 2,497,281,120바이트 파일을 재사용해 전체 해시를 검증하고 원격 고정 버전에서 4,096바이트를 읽어 대조했습니다. 2.5GB 전체 신규 다운로드는 실행하지 않았습니다.
- 중복 실행은 사용 중인 8089 포트를 안내하고 중단했습니다. 기존 서버의 응답은 유지됐습니다. -Stop으로 실행 스크립트가 기동한 세 프로세스의 종료 및 포트 반환을 확인하고 재시작했습니다. 터미널 강제 종료나 Ctrl+C는 별도 실험하지 않았습니다.
- pnpm test 17/17, pnpm build 성공. Plotly 포함 메인 JS 1,870.74 kB, gzip 638.88 kB로 번들 크기 경고가 남았습니다. Python 기존 세 모듈 65/65, 설치 스크립트 단위 테스트 3/3, 시스템 10/10, 총 95건 성공, 실패 및 건너뜀 0건입니다. 빌드와 수동 확인은 95건에 포함하지 않았습니다.
- 단위 테스트에서 모델 타임아웃, 잘못된 함수·인수, 실행 예외, 한도 도달 시 보고서 차단 등을 모의했습니다. 시스템 테스트 10건 중 2건은 CSV 및 프론트엔드와 Python 계산 대조, 8건은 실제 로컬 모델 테스트입니다. 실모델 테스트는 FastAPI TestClient가 localhost의 llama-server를 호출했습니다. 브라우저에서는 실제 FastAPI와 프록시를 사용했습니다.

## 브라우저에서 관찰한 실행 기록

Windows용 Codex 내장 브라우저로 `http://localhost:5173/`에 접속했습니다. 아래는 파일 선택기, 화면 상태, 다운로드 이벤트 및 저장된 파일을 확인한 기록입니다. 테스트용 표본만 사용했습니다.

| 동작 | 관찰 결과 |
|---|---|
| 개발 서버 실패 재현 | Plotly 의존성 has-hover의 global 참조 오류로 빈 화면. Vite 의존성 변환 설정 수정 후 재로딩 성공 |
| 서비스 중단 테스트 | llama-server 중단 후 연결 실패 안내와 다시 시도 버튼 표시. FastAPI 중단 후 재시도 실패, 새로고침 시 DEMO MODE 및 AI 세션 사용 불가, 전송 비활성화. 오류 시 새 보고서 없음 |
| 세션 만료 처리 | 서버 재시작으로 사라진 세션에서 CSV 재업로드 안내 확인. 30분 자연 만료는 단위 테스트에서 처리 |
| 합성 wafer_overlap.csv | 업로드 완료 4장, 시작 A. 질문 1에 rank_wafers_by_yield → D, 검사 2개 중 PASS 0, FAIL 2, INACTIVE 2 제외, 수율 0.0%. 보고서 생성 |
| WM-811K 표본 재업로드 | 4장, 시작 lot1-W1. 이전 보고서 버튼 0개. 새 질문 입력 가능 |
| 질문 3 | AI 응답 대기 중 → 순위 → 공간 패턴 → Bin → 중첩 순으로 도구 완료 기록이 추가됨. 추가 분석 검토 중, 조사 보고서 작성 및 근거 검증 중, 조사 완료 확인. 순간적인 실행 중 이벤트는 API 테스트에서도 검증 |
| 보고서 | lot5-W1, 수율 86.4%, PASS 2125, FAIL 335, 검사 2460, INACTIVE 614. 규칙 점수 Edge ring 74/100. Bin 335개 모두 Unassigned. 반복 136곳. (0,20)에서 검사 4장 중 3장 FAIL. Lot 혼합과 좌표 배치 불일치 경고, 공정 원인 보류, 추가 확인 항목 표시 |
| 복사와 저장 | 복사 완료 표시. 클립보드는 2,515자, 수율, 반복 위치, Bin 수와 한계 포함. Markdown 저장 이벤트로 생성된 파일을 디스크에서 다시 읽어 2,515자와 주요 수치, 가설과 확인 항목 검증 |
| 지도와 기존 메뉴 | lot5-W1 지도에서 86.4%, FAIL 335. Bin Pareto의 Unassigned 335개, Quadrant, Yield comparison, Pattern Review 및 Stacked 화면 확인. 전체 Lot → lot5 → 전체 Lot 변경에 따라 반복 위치 136 → 0 → 136 |
| 최종 재시작 후 질문 2 | 데모 로딩 중 선택한 AI 메뉴 유지. WM-811K 업로드 후 lot1-W1에서 시작해 순위 → lot5-W1 Bin → lot5-W1 공간 패턴 → 보고서. 정상 실행 탭에서 수집한 브라우저 오류·경고 없음 |

다운로드 파일 `waferiq-investigation (6).md`의 SHA-256은 `A735CEF086FF3EB51885946435D6BE3F321A1D19768B60015FDDE1155FB877EB`입니다. 브라우저 탭이나 서버를 닫아도 다운로드 파일은 유지됩니다. 아래는 이 PC에서 사용한 CSV의 SHA-256입니다. Git 체크아웃 시 줄바꿈이 바뀌면 달라질 수 있습니다.

- wm811k_sample.csv · `B0B75E5F4EBC948A429A9604C3836A8273A20ABCD276000B9CA4F76DCA79FF0A`
- wafer_overlap.csv · `875D6746E67FCD0A859AC4DFF39871B7A3E38300A6C2155C36842D7CE3DDCEFA`
- wafer_lots_synthetic.csv · `9DD69C53872EDD6B88ADB4000746D2F2D9EF67C75C9F3F06B73044B3EFB70D14`

## 실제 로컬 모델 통합 테스트 출력

`RUN_LOCAL_LLM=1`로 실행한 `python -m unittest tests.test_system -v`의 최종 로그입니다. 도구 경계에서 요청과 실제 Python 실행을 대조했습니다. prior_results는 후속 모델 입력의 도구 결과 참조, compact_tools는 재시도 시 전달한 근거 목록, report_refs는 별도 보고서 요청의 근거 참조입니다. 모델의 호출과 Python 결과, 화면 로그 순서를 대조하고 보고서의 증거 번호를 검사했습니다. 함수 선택을 모델 대신 수행하지 않습니다.

초기 실행에서는 질문 3이 두 차례 출력 한도를 넘어 중단됐습니다. 어순에 따른 조사 대상 제약을 보완하고 모델에 후속 함수 호출만 요청했습니다. 최종 실행에서도 이 질문에서 출력 한도에 한 번 도달해 기존 세 결과의 요약으로 재시도했고, 새 모델 응답으로 중첩을 실행했습니다. 실패한 모델 요청을 도구 실행으로 계산하지 않았습니다. 결과와 시간은 PC, 모델과 질문에 따라 달라집니다.

```text
test_typescript_python_parity (tests.test_system.IntegrationTests.test_typescript_python_parity) ... ok
test_wm811k_reference (tests.test_system.IntegrationTests.test_wm811k_reference) ... ok
wm811k_sample.csv 수율이 가장 낮은 웨이퍼를 찾아줘. [{"prior_results": [], "lowest": null, "calls": [["rank_wafers_by_yield", {}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1], "calls": [], "report": true}]
['[1] 전체 4장 · 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614']
test_1_lowest (tests.test_system.LiveAgentTests.test_1_lowest) ... ok
wafer_overlap.csv 현재 웨이퍼의 주요 불량 Bin과 공간적 불량 패턴을 분석해 줘. [{"prior_results": [], "lowest": null, "calls": [["analyze_bin_pareto", {"wafer_id": "A"}], ["analyze_spatial_patterns", {"wafer_id": "A"}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1, 2], "calls": [], "report": true}]
['[1] A · Bin 7 · FAIL 2/4 · 50.0% · 누적 50.0%', '[2] A · Localized cluster · 규칙 점수 99/100 (AI 확률 아님)']
test_2_current (tests.test_system.LiveAgentTests.test_2_current) ... ok
wm811k_sample.csv 수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘. [{"prior_results": [], "lowest": null, "calls": [["rank_wafers_by_yield", {}]], "report": false}, {"prior_results": [1], "lowest": "lot5-W1", "calls": [["analyze_bin_pareto", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [1, 2], "lowest": "lot5-W1", "calls": [["analyze_spatial_patterns", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [1, 2, 3], "lowest": "lot5-W1", "calls": [["analyze_stacked_wafer", {}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1, 2, 3, 4], "calls": [], "report": true}]
['[1] 전체 4장 · 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614', '[2] lot5-W1 · Unassigned · FAIL 335/335 · 100.0% · 누적 100.0%', '[3] lot5-W1 · Edge ring · 규칙 점수 74/100 (AI 확률 아님)', '[4] 전체 4장 · 같은 좌표에서 두 번 이상 FAIL · 136곳 (상위 8곳 표시) · (0, 20) · FAIL 3/4장 · 75.0% · 배치 불일치']
test_3_final (tests.test_system.LiveAgentTests.test_3_final) ... ok
Lot 001 [('rank_wafers_by_yield', None, '선택 2 / 5장'), ('analyze_bin_pareto', 'B', 'B'), ('analyze_spatial_patterns', 'B', 'B'), ('analyze_stacked_wafer', None, '선택 2 / 5장')]
test_4_final_with_selected_lot (tests.test_system.LiveAgentTests.test_4_final_with_selected_lot) ... ok
wm811k_sample.csv 가장 수율이 낮은 웨이퍼를 종합 조사하고 엔지니어가 확인해야 할 항목을 정리해 줘. [{"prior_results": [], "lowest": null, "calls": [["rank_wafers_by_yield", {}]], "report": false}, {"prior_results": [1], "lowest": "lot5-W1", "calls": [["analyze_spatial_patterns", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [1, 2], "lowest": "lot5-W1", "calls": [["analyze_bin_pareto", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [1, 2, 3], "lowest": "lot5-W1", "error": "output_limit"}, {"prior_results": [], "lowest": null, "compact_tools": ["rank_wafers_by_yield", "analyze_spatial_patterns", "analyze_bin_pareto"], "calls": [["analyze_stacked_wafer", {}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1, 2, 3, 4], "calls": [], "report": true}]
['[2] lot5-W1 · Edge ring · 규칙 점수 74/100 (AI 확률 아님)', '[1] 전체 4장 · 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614', '[3] lot5-W1 · Unassigned · FAIL 335/335 · 100.0% · 누적 100.0%', '[4] 전체 4장 · 같은 좌표에서 두 번 이상 FAIL · 136곳 (상위 8곳 표시) · (0, 20) · FAIL 3/4장 · 75.0% · 배치 불일치']
test_comprehensive_inverted_word_order (tests.test_system.LiveAgentTests.test_comprehensive_inverted_word_order) ... ok
wm811k_sample.csv 최저 수율 웨이퍼를 찾아서 Bin과 공간 패턴을 분석해 줘. [{"prior_results": [], "lowest": null, "calls": [["rank_wafers_by_yield", {}]], "report": false}, {"prior_results": [1], "lowest": "lot5-W1", "calls": [["analyze_bin_pareto", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [1, 2], "lowest": "lot5-W1", "calls": [["analyze_spatial_patterns", {"wafer_id": "lot5-W1"}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1, 2, 3], "calls": [], "report": true}]
['[2] lot5-W1 · Unassigned · FAIL 335/335 · 100.0% · 누적 100.0%', '[1] 전체 4장 · 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614', '[3] lot5-W1 · Edge ring · 규칙 점수 74/100 (AI 확률 아님)']
test_lowest_bin_spatial (tests.test_system.LiveAgentTests.test_lowest_bin_spatial) ... ok
test_real_single_and_multi (tests.test_system.LiveAgentTests.test_real_single_and_multi) ... ok
wafer_overlap.csv 현재 웨이퍼의 PASS, FAIL, 수율을 요약하고 사분면별 불량을 분석해 줘. [{"prior_results": [], "lowest": null, "calls": [["get_wafer_summary", {"wafer_id": "A"}], ["analyze_quadrants", {"wafer_id": "A"}]], "report": false}, {"prior_results": [], "lowest": null, "report_refs": [1, 2], "calls": [], "report": true}]
['[1] A · 수율 55.6% · 검사 9 · PASS 5 · FAIL 4 · 불량률 44.4% · INACTIVE 0', '[2] A · Q1 · FAIL 2/4 · 50.0% · 최고 불량률 / Q2 · FAIL 1/2 · 50.0% · 최고 불량률 / Q4 · FAIL 1/2 · 50.0% · 최고 불량률']
test_summary_and_quadrants (tests.test_system.LiveAgentTests.test_summary_and_quadrants) ... ok

----------------------------------------------------------------------
Ran 10 tests in 516.244s

OK
```
