# WaferIQ · AI Yield Agent

## 빠른 실행

저장소 루트에서 Python 3.12, Node.js 22.18 이상과 pnpm을 사용합니다. PowerShell 기준입니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env -NoClobber
```

기존 `.env`가 있다면 유지하고 필요한 항목만 편집합니다. 로컬에서는 `VITE_API_BASE=`로 비워 Vite 프록시를 사용합니다. 원격 서버를 이용할 때만 백엔드 주소를 지정합니다. 비밀값은 서버에서만 읽습니다. 키가 없는 기본 설정에서는 일반 대시보드를 쓸 수 있고 AI 채팅 전송은 비활성화됩니다.

- **OpenAI** 모드는 `AGENT_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-5.4-mini`를 설정합니다. [Function Calling](https://developers.openai.com/api/docs/guides/function-calling?api-mode=chat)과 JSON Schema 구조화 응답을 모두 지원하는 [Chat Completions 모델](https://developers.openai.com/api/docs/models/gpt-5.4-mini)을 사용하세요. API 요금이 발생할 수 있습니다. 질문, 웨이퍼 ID와 도구 요약이 외부로 전송되므로 승인된 데이터만 사용하세요. 프론트엔드 변수나 저장소에 키를 넣지 마세요.
- **로컬** 모드는 `AGENT_PROVIDER=local`, `LOCAL_MODEL=qwen`으로 변경합니다. 키는 비워 둡니다. 별도 터미널에서 [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13504)의 llama-server와 [Qwen3-4B-Instruct-2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) 모델을 사용해 아래 명령을 실행합니다. 모델과 실행 파일은 Git에 포함되지 않습니다. 서버는 이 컴퓨터의 8089 포트에만 연결됩니다.

Windows CPU 검증 환경에서는 `llama-b13504-bin-win-cpu-x64.zip`을 `work/llm/llama13504`에 풀고 `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`를 `work/llm/qwen4.gguf`로 저장했습니다. 다른 경로를 쓰면 아래 명령의 두 파일 경로를 바꿔 주세요.

```powershell
.\work\llm\llama13504\llama-server.exe -m work/llm/qwen4.gguf --host 127.0.0.1 --port 8089 -c 8192 -np 1 -t 6 --jinja -a qwen
```

백엔드 터미널에서 다음 명령을 실행합니다. 개발 중 서버가 재시작되면 파일을 다시 불러옵니다.

```powershell
python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8000
```

프론트엔드 터미널에서 다음 명령을 실행하고 [로컬 대시보드](http://127.0.0.1:5173/)를 엽니다.

```powershell
pnpm install --frozen-lockfile
pnpm dev
```

## 시연

1. **Upload CSV**에서 [합성 검산 파일](../sample_data/wafer_overlap.csv)을 엽니다. A가 선택된 상태에서 **AI Yield Agent**로 이동합니다.
2. 예제 버튼을 선택하고 전송합니다. Enter로 전송하고 Shift+Enter로 줄을 바꿉니다.
   - 이 웨이퍼에서 가장 많이 발생한 불량 Bin을 분석해 줘.
   - 사분면별 불량률을 비교해 줘.
   - 수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘.
3. 단일 Bin 질문은 A의 Bin 7이 4개 중 2개입니다. 종합 조사에서는 최저 수율 D를 확인합니다. 검사 2개가 모두 FAIL이고 Bin 0과 Bin 7이 각각 1개입니다. 반복 위치는 전체 4곳입니다. 검사 표본이 작으므로 공정 이상으로 단정할 수 없습니다.
4. 조사 중 완료된 도구와 주요 계산값이 순차 표시됩니다. 펼치면 원본 요약 JSON을 확인할 수 있습니다. 완료된 보고서에서 근거 항목을 펼치거나 웨이퍼 지도로 이동하고, 보고서를 복사하거나 Markdown으로 내려받습니다.
5. [WM-811K 공개 표본](../sample_data/wm811k_sample.csv)으로 바꾸면 대화와 결과가 초기화됩니다. 새 세션에서 같은 질문을 실행하세요. 이 자료에는 전기적 Bin이 없습니다.

## Lot 범위와 검산

Stacked Wafer Map과 AI Yield Agent의 Lot 선택은 같은 체크박스 목록을 사용합니다. 업로드한 파일에 `lot_id` 또는 `lotName`이 있으면 특정 Lot만 선택할 수 있습니다. 중첩·수율 순위는 전송 시점의 선택 범위를 사용합니다. 현재 웨이퍼 질문은 상단 선택기를 따릅니다. 최저 수율 조사에서는 순위 도구가 반환한 ID로 후속 도구를 제한합니다. 새 파일은 전체 선택으로 시작합니다.

[합성 Lot 검산 파일](../sample_data/wafer_lots_synthetic.csv)에서 001을 선택하고 “여러 웨이퍼에서 반복적으로 불량이 발생한 위치를 찾아줘.”를 실행합니다. A와 B의 (0, 0)은 검사 2장, FAIL 2장입니다. 002를 선택하면 C의 수율은 100%이고 D는 미검사입니다. 두 장의 좌표 배치가 달라 경고가 표시됩니다. 전체 파일은 001, 002, 미상 1장으로 구성됩니다. Lot을 알 수 없는 E를 특정 Lot에 포함하지 않습니다.

Lot 혼합과 좌표 배치 불일치는 독립적으로 판단합니다. 제품, 기준점, 방향, Die 간격 정보가 없어 물리적 정렬은 확인할 수 없습니다. 혼합 또는 배치 불일치가 있으면 중첩 보고서는 공정 원인 가설을 보류합니다. 좌표별 검사 분모는 PASS와 FAIL만 포함합니다.

## 구조와 제한

- `GET /api/agent/status`는 설정 여부를 반환합니다. 실제 모델 연결은 질문 전송 시 검사합니다. `GET /api/demo`와 `POST /api/analyze`가 성공하면 AI 설정 시 임의의 `agent.session_id`를 발급합니다. 원시 맵은 별도의 LLM 입력으로 전송하지 않습니다. 파일마다 세션이 다르고 유효 시간은 생성 후 30분입니다. 프로세스 메모리에 최근 12개, 전체 60만 Die까지 보관하며 오래된 항목을 먼저 제거합니다. 만료된 데이터는 다음 요청 시 정리합니다. 단일 서버 프로세스용입니다.
- `POST /api/agent/investigate`에 `session_id`, `wafer_id`, `question`을 JSON으로 전달합니다. 선택 항목 `wafer_ids`는 순위와 중첩의 대상 ID 목록입니다. 생략하면 전체 파일을 사용합니다. 빈 목록, 중복 또는 파일에 없는 ID는 422로 거부합니다. 상태·Bin 표시 필터는 적용하지 않습니다. 기본 응답은 steps와 report가 포함된 JSON입니다. `?stream=true`는 완료된 단계마다 step을 보내고 report 또는 error로 끝나는 NDJSON입니다. 세션 ID는 접근 토큰처럼 보호하세요. AI 대화는 최근 12건을 화면에서만 유지하고 매 질문은 별도 조사로 처리합니다.
- 모델이 여러 함수를 한 번에 요청하면 전체 목록을 먼저 검증합니다. 통과한 호출을 순서대로 처리합니다. 실행 중 오류가 생기면 앞서 완료된 단계까지만 로그에 남기고 보고서를 만들지 않습니다.
- [agent.py](../backend/agent.py)가 질문과 이전 호출의 관찰 요약에 따라 모델에 다음 함수를 요청합니다. 질문에 명시된 항목을 빠뜨리지 않도록 종료 가능 여부와 허용 목록을 제한합니다. 최저 수율이 요구되면 순위 결과를 받은 후에만 개별 대상 분석을 허용합니다. 모델이 요청한 도구만 실행합니다. 중복·비허용 호출이나 잘못된 ID는 거부합니다. `submit_investigation`은 분석을 끝내는 제어 신호입니다.
- [report.py](../backend/report.py)는 실제 계산으로 관찰 결과와 근거를 작성합니다. 모델은 구조화된 응답으로 핵심 근거와 공학적 가설·조치의 우선순위를 선택합니다. 근거 번호와 점검 항목을 검증한 뒤 허용된 한국어 문구로 조립합니다. 수치와 원인에 대한 자유 서술은 최종 보고서에 들어가지 않습니다. 임의 장비 이력이나 공정 원인 확정, 학습된 불량 분류 모델은 지원하지 않습니다.
- 1회 조사당 도구 선택 루프 7회, 분석 호출 상한 8개, 동시에 1개씩 실행합니다. 마지막 보고서 작성과 출력 한도 초과 시 선택·작성 단계별 1회 재시도를 포함해 최대 10번 모델을 호출합니다. 호출당 문맥은 JSON 24,000바이트 이내, 생성은 OpenAI 900토큰, 로컬 180토큰까지입니다. 전체 시간 제한은 OpenAI 100초, 로컬 300초입니다. 프로세스당 시간당 60회로 모델 요청을 제한합니다. 금액 단위 결제 차단은 제공하지 않습니다. 로컬 개발용이며 공개 서비스 전에는 사용자 인증, 영속 세션·공유 할당량과 운영 비용 관리가 필요합니다.

### 도구 계약

[계산 모듈](../backend/yield_tools.py)의 단일 도구는 정확한 `wafer_id`를 받고 전체 도구는 빈 객체를 받습니다. 전체 결과는 로컬 함수로 계산합니다. 모델에는 도구별 주요 관찰 세 줄까지 전달합니다. 사분면과 공간 규칙은 네 항목을 모두 다룰 수 있도록 네 줄까지 허용합니다. 실행 로그에는 순위·Bin·반복 좌표를 각각 최대 8개까지 제공합니다.

| 함수 | 범위 | 결과 |
| --- | --- | --- |
| get_wafer_summary | 단일 | PASS, FAIL, INACTIVE, 검사 수, 수율과 불량률 |
| rank_wafers_by_yield | 선택 범위 | 반올림 전 수율 오름차순, 최저 ID, 미검사 목록. 동률은 파일 순 |
| analyze_bin_pareto | 단일 | FAIL 기준 Bin별 수량, 비율, 누적 비율. 미지정과 0 구분 |
| analyze_spatial_patterns | 단일 | 기존 규칙 점수 4개와 구역별 통계. UI 상위 3개 유지 |
| analyze_stacked_wafer | 선택 범위 | Lot 구성과 배치 차이, 동일 X,Y의 검사 수, FAIL, 불량률과 2회 이상 반복 위치. 누락·비활성 제외 |
| analyze_quadrants | 단일 | 활성 Die 평균 좌표 기준 Q1~Q4별 PASS, FAIL, 검사 수와 불량률. 경계는 우·상 포함 |

## 공개 표본과 재현

[Kaggle QINGYI WM-811K v1](https://www.kaggle.com/datasets/qingyi/wm811k-wafer-map)의 CC0 공개 자료에서 행 0, 44, 100, 134를 추출했습니다. [원본 필드 정의](https://github.com/makinarocks/awesome-industrial-machine-datasets/blob/master/data-explanation/WM-811K%28LSWMD%29/README.md)에 따라 값 0은 Die가 없는 위치입니다. UI에서 이를 INACTIVE로 표현해 검사 수에서 제외하고 1은 PASS, 2는 FAIL로 변환했습니다. 원본 행과 열을 뒤바꾸지 않고 X는 열, Y는 높이에서 1과 행 번호를 뺀 값으로 변환했습니다. 원본 lotName, waferIndex, failureType, sourceIndex는 CSV에 보존하며 라벨은 검산용으로만 사용합니다.

| ID | 원본 라벨 | PASS | FAIL | 제외 | 수율 | 기존 규칙 1위 |
|---|---|---:|---:|---:|---:|---|
| lot1-W1 | none | 1595 | 88 | 477 | 94.8% | Edge ring |
| lot2-W20 | Center | 2145 | 315 | 614 | 87.2% | Edge ring |
| lot5-W1 | Edge-Ring | 2125 | 335 | 614 | 86.4% | Edge ring |
| lot6-W10 | Scratch | 2254 | 206 | 614 | 91.6% | Edge ring |

라벨 none은 무불량을 의미하지 않습니다. 이 표본에서 기존 규칙 1위와 라벨이 일치한 것은 Edge-Ring 한 장입니다. 규칙은 검증된 분류기나 원인 진단 모델로 사용할 수 없습니다. 여러 Lot과 다른 크기의 맵을 포함하므로 같은 좌표 136곳의 반복 FAIL은 연산 검증용입니다. 물리적 반복 위치로 해석하려면 정렬과 제품 조건을 먼저 확인해야 합니다.

원본 재추출은 선택 사항입니다. ZIP 안의 LSWMD.pkl을 실행하거나 역직렬화하지 마세요. 변환기는 SHA-256이 일치하는 버전의 리터럴만 읽습니다. 원본은 약 2.1GB로 저장소에서 제외했습니다.

```powershell
New-Item -ItemType Directory -Force work
curl.exe -fL https://api.kaggle.com/v1/datasets/download/qingyi/wm811k-wafer-map -o work/wm811k.zip
Expand-Archive -LiteralPath work/wm811k.zip -DestinationPath work/wm811k
python scripts/wm811k_sample.py work/wm811k/LSWMD.pkl work/recreated.csv
```

## 테스트

```powershell
pnpm test
pnpm build
python -m unittest backend.test_main backend.test_agent backend.test_yield_tools -v
# 실제 llama-server가 켜져 있을 때만 실행
$env:RUN_LOCAL_LLM='1'
python -m unittest tests.test_system -v
```

기본 테스트는 API 비용 없이 실행합니다. 에이전트 단위 테스트는 모의 모델 응답으로 검증하고, 별도 LiveAgentTests는 실제 로컬 모델에 질문을 보냅니다. RUN_LOCAL_LLM을 설정하지 않으면 실제 모델 테스트는 건너뜁니다. 통합 테스트는 5개 CSV를 TypeScript와 Python으로 각각 분석해 Lot 구성과 좌표별 집계를 대조합니다.

## 로컬 검증 기록

[실제 다운로드한 WM-811K 조사 보고서](wm811k-investigation.md)는 공개 표본을 불러온 뒤 위 종합 질문을 전송해 얻었습니다. Qwen이 수율 순위, lot5-W1의 Bin과 공간 규칙, 전체 반복 위치 순서로 도구를 호출했습니다. 모델과 실행 환경에 따라 호출 순서나 점검 우선순위는 달라질 수 있습니다. 이 문서는 시연 결과이며 애플리케이션에서 읽지 않습니다.

| 검증 항목 | 결과 |
| --- | --- |
| pnpm test 및 pnpm build | PASS · 15건 및 빌드 성공. Plotly 포함 번들 크기 경고 |
| Python 기본 분석, 에이전트, 계산 모듈 | PASS · 19건, 21건, 9건 |
| CSV 교차 검산과 공개 표본 | PASS · 2건 |
| Qwen 실제 단일·다단계 API 요청 | PASS · 4건에서 질문 5개 실행 |
| 브라우저 | PASS · CSV 교체와 대화 초기화, Lot 선택, 질문 3개와 동일 Lot 중첩, 진행 로그, 지도 이동, 보고서 복사, Markdown 및 통계 CSV 다운로드, Bin 필터와 사분면 강조, 4장 비교 |
| OpenAI 유료 API 및 운영 환경 | 미실행 · 키 미설정, 운영 배포 제외 |

### 실제 모델로 재현한 질문

로컬 Qwen3-4B-Instruct-2507 Q4_K_M으로 [시스템 테스트](../tests/test_system.py)를 실행했습니다. 각 질문에 대해 모델이 요청한 도구·인수, 실제 실행한 함수, 순차 전송된 단계와 보고서의 근거 번호를 대조했습니다.

1. “수율이 가장 낮은 웨이퍼를 찾아줘.” 공개 표본에서 `rank_wafers_by_yield`가 lot5-W1을 반환했습니다. 검사 2,460개, PASS 2,125개, FAIL 335개, 수율 86.4%, 불량률 13.6%입니다.
2. “현재 웨이퍼의 불량 Bin과 공간 패턴을 분석해 줘.” 합성 wafer_overlap.csv의 A에서 `analyze_bin_pareto` → `analyze_spatial_patterns`를 실행했습니다. Bin 7은 2개, Bin 0과 미지정은 각각 1개입니다. Localized cluster 99점과 Center cluster 25점은 규칙 점수입니다. 처음에는 모델이 요청한 두 함수를 서버가 거절했습니다. 일괄 검증 후 순차 실행하도록 수정해 같은 질문을 다시 통과했습니다.
3. 위 종합 질문을 공개 표본에서 실행했습니다. 현재 선택은 lot1-W1이었고 순위 결과를 받은 후 두 개별 도구가 모두 lot5-W1을 사용했습니다. 4개 Lot과 좌표 배치 차이가 있어 중첩 136곳으로 공정 원인을 추론하지 않았습니다.

클립보드 쓰기가 차단되는 브라우저에는 전체 보고서를 선택해 직접 복사할 수 있는 입력란이 표시됩니다. 재검증 환경에서는 직접 복사가 성공해 권한 차단 시의 수동 복사 경로는 별도 검증하지 않았습니다.
