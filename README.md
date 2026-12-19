# Wafer Defect Analysis Dashboard

반도체 웨이퍼 불량 분석 대시보드입니다. CSV를 업로드하면 FastAPI가 유효성을 검사하고 pandas/NumPy로 수율, 방사형 구역, 공간 패턴을 계산합니다. 프론트엔드는 React + TypeScript + Tailwind CSS + Plotly로 웨이퍼맵과 분석 결과를 보여줍니다.

## 현재 구현된 기능

**[AI Yield Agent 실행 안내](docs/yield-agent.md)** 에서 서버 환경변수, OpenAI 및 로컬 Qwen 설정, 다단계 조사 시연, 공개 표본과 테스트 방법을 확인할 수 있습니다.

- CSV 업로드와 서버 측 형식·값 검증
- PASS / FAIL / INACTIVE die 시각화
- Plotly 확대, 이동, hover 및 클릭 선택, 선택한 Die의 좌표·판정·Bin 확인
- 상태 및 Bin 필터, Bin별 색상·개수·비율·불량 개수, 사용자 검사 유형명
- 전체 die, 정상 die, 불량 die, 비활성 die, 수율, 불량률 KPI
- 규칙 기반 `Edge ring`, `Center cluster`, `Scratch / line`, `Localized cluster` 후보 분석
- 규칙 점수는 공간 규칙의 heuristic signal strength이며 AI 확률·정확도가 아님을 명시
- 한 파일의 여러 웨이퍼를 4장 또는 8장씩 비교하고 단일 웨이퍼로 전환
- 분석 통계 CSV 다운로드 및 데모 CSV 다운로드
- API 장애 시에도 화면 확인을 위한 프론트엔드 로컬 fallback 데이터

## 2차 분석 기능 사용법

**Lot별 중첩 검증**에는 [합성 예제](sample_data/wafer_lots_synthetic.csv)를 사용합니다. Stacked Wafer Map과 AI Yield Agent에서 Lot을 선택하면 수율 순위와 중첩 범위가 함께 바뀝니다. 001은 같은 배치 2장, 002는 다른 배치 2장이고 E는 Lot 미상입니다. 두 Lot을 섞으면 경고가 표시됩니다. 같은 Lot에서도 제품, 원점, 방향, Die 간격을 확인하세요.

선택 열 `lot_id`와 `lotName`은 앞뒤 공백을 없앤 문자열로 읽습니다. 파일 전체에서 웨이퍼 ID가 고유해야 하며 같은 웨이퍼의 여러 행에 하나의 Lot 값만 있으면 그 값을 사용합니다. 두 열 또는 같은 웨이퍼의 Lot 값이 서로 충돌하면 업로드를 거부합니다. Lot이 비어 있으면 미상으로 두고 웨이퍼 이름에서 추정하지 않습니다.

[부분 중첩 예제 CSV](sample_data/wafer_overlap.csv)를 **Upload CSV**로 열고 왼쪽 메뉴에서 분석을 선택합니다. 중첩 지도, 여러 장의 Pareto, 수율 비교는 체크한 웨이퍼 목록을 공유하며 처음에는 전체가 선택됩니다. 현재 웨이퍼의 Pareto와 사분면 분석에는 상단 **Wafer** 선택기를 사용합니다. 지도의 상태·Bin 필터는 분석 분모에 영향을 주지 않습니다.

- **Stacked Wafer Map**에서 FAIL 횟수와 불량률을 전환할 수 있습니다. 좌표에 마우스를 올리거나 클릭하면 해당 위치의 검사 웨이퍼 수와 FAIL 수, 불량률이 표시됩니다. CSV의 동일한 정수 (X, Y)를 이동·회전 없이 겹치며, 좌표가 없거나 INACTIVE인 웨이퍼는 해당 위치의 분모에서 제외합니다. 좌표 집합이 다르면 경고를 표시합니다. 물리적 원점·방향·Die 간격은 파일 간 일치 여부를 별도로 확인해야 합니다. 2회 이상 FAIL인 위치를 반복 목록에 표시하며 원인을 추정하지 않습니다.
- **Bin Pareto**에서 **Current wafer**와 **Selected wafers**를 전환합니다. 막대는 Bin distribution의 Fail die 열을 대상 웨이퍼별로 더한 값이고, 선은 해당 범위 전체 FAIL 대비 누적 비율입니다. 누락된 Bin은 Unassigned로 묶고 실제 Bin 0과 구분합니다. 검사 유형명은 **Bin analysis**에서 입력합니다. 막대나 표의 Bin을 클릭하면 해당 FAIL이 있는 첫 웨이퍼에 FAIL·Bin 필터가 적용됩니다.
- **Quadrant analysis**는 Core / Mid / Edge와 같은 활성 Die의 평균 좌표를 중심으로 삼습니다. X가 중심 이상이면 오른쪽, Y가 중심 이상이면 위쪽입니다. Q1은 우상, Q2는 좌상, Q3는 좌하, Q4는 우하이며 중심점은 Q1에만 포함됩니다. 행을 클릭하면 현재 웨이퍼의 단일 지도로 이동하고 상태·Bin 필터를 유지한 채 해당 영역의 검사 Die를 강조합니다. **강조 해제**를 누르면 같은 필터에서 모든 영역이 원래 밝기로 돌아옵니다.
- **Yield comparison**에서 수율순으로 정렬하고 행을 클릭하면 해당 웨이퍼의 전체 지도가 열립니다. 수율은 PASS / (PASS + FAIL) × 100, 불량률은 FAIL / (PASS + FAIL) × 100입니다. 검사 수가 0이면 화면에 — 로 표시하고 정렬 시 맨 뒤에 둡니다. 기존 API와 통계 CSV의 미검사 수율 값은 호환성을 위해 0으로 유지합니다. 공정 합격 기준은 적용하지 않습니다.

### 예제 검산

예제 4장에는 헤더를 제외하고 30개 행이 있습니다. PASS 15개와 FAIL 11개를 합친 검사 수는 26개이며 INACTIVE 4개는 검사 수에서 제외합니다.

| 확인할 화면 | 기대 결과 |
| --- | --- |
| 중첩 지도 | 반복 위치 4개. (0, 0)은 4장 중 3장 FAIL로 75%. (-1, 0)은 B가 INACTIVE이고 C에 좌표가 없어 2장 중 2장 FAIL로 100% |
| 전체 Pareto | Bin 7, 8, 0, Unassigned 순으로 4, 3, 2, 2개. 누적 36.4%, 63.6%, 81.8%, 100% |
| A의 사분면 | 중심 (0, 0). Q1부터 Q4까지 FAIL / 검사 수는 2/4, 1/2, 0/1, 1/2 |
| 수율 오름차순 | D 0.0%, A 55.6%, B 62.5%, C 71.4% |

### 분석 함수 입출력

[`src/analytics.ts`](src/analytics.ts)는 React와 독립적으로 동작합니다. FastAPI가 검증한 웨이퍼의 `wafer_id`와 `dies` 배열을 사용합니다. 각 Die에는 정수 `x`, `y`, 정규화된 `status`, 정수 또는 `null`인 `bin`이 필요합니다. 웨이퍼 ID와 웨이퍼 내부 좌표는 각각 고유해야 합니다. 반환값은 JSON으로 직렬화할 수 있고, 백분율은 반올림 전 값이며 분모가 0이면 `null`입니다.

| 함수 | 반환값 |
| --- | --- |
| `stackedWafer(wafers)` | 배치 차이 `layoutMismatch`, 좌표별 `cells`, 반복 위치 `repeated`. 각 위치는 x, y, pass, fail, tested, failRate 포함 |
| `binPareto(wafers)` | 전체 FAIL 수 `failures`, Bin 누락 FAIL 수 `unassigned`, bin, fail, cumulativePct를 담은 `rows` |
| `quadrantAnalysis(wafer)` | 중심 `center`와 id, pass, fail, tested, failRate를 담은 사분면별 `rows` |
| `yieldComparison(wafers, order)` | wafer_id, pass, fail, tested, yieldPct 배열. order는 기본 `asc` 또는 `desc` |

## 1차 개선 기능 사용법

1. **Upload CSV**에서 [8장 비교 예제](sample_data/wafer_bins.csv)를 엽니다. 첫 웨이퍼 `001`은 PASS 2개, FAIL 3개, INACTIVE 1개로 수율은 2/5 = 40.0%입니다.
2. **Wafer Map**에서 Die를 클릭하면 지도 아래에 선택한 Die의 정보가 표시됩니다. 휠로 확대하고 드래그로 이동합니다. 더블클릭하면 전체 좌표 범위로 돌아갑니다.
3. **Bin analysis**의 Test type에 검사 유형명을 입력하고 지도에서 **Bin** 색상 모드를 선택합니다. 이름은 사용자가 입력한 라벨이며 측정값이나 불량 원인을 추정하지 않습니다. 현재 파일 내 모든 웨이퍼에서 같은 번호에 적용되고, 다른 파일이나 데모를 불러오거나 새로고침하면 초기화됩니다.
4. 상태 버튼은 중복 선택할 수 있습니다. Bin을 선택하면 두 조건을 모두 만족하는 Die만 표시됩니다. **Reset filters**로 모두 다시 표시합니다. 필터는 단일·비교 지도에만 적용됩니다. KPI, 규칙 신호, 구역 통계와 CSV 다운로드는 선택 웨이퍼 전체 기준입니다.
5. **Compare wafers**에서 각 웨이퍼의 전체 수율과 불량 개수를 비교합니다. 5장 이상이면 4장/8장 보기와 페이지 이동을 사용합니다. 지도별 좌표 범위를 독립적으로 맞추므로 그림 크기는 물리적 크기를 뜻하지 않습니다. 상세 조회는 비교 카드, 상단 선택기 또는 **Wafer list**에서 웨이퍼를 선택합니다.

Bin 비율은 각 Bin의 Die 수를 비활성 Die를 포함한 전체 행 수로 나눕니다. Fail die 열은 그중 FAIL인 수입니다. 수율·불량률 분모는 기존과 동일하게 PASS + FAIL입니다. Bin으로 PASS/FAIL을 추론하지 않습니다. 기존 공간 규칙과 AI Yield Agent의 조사 제안은 별도로 표시합니다.

## CSV 입력 형식

필수 컬럼은 아래 네 가지입니다. 한 파일에 여러 `wafer_id`를 넣을 수 있습니다.

| 컬럼 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `wafer_id` | string | 예 | 웨이퍼 식별자, 예: `WFR-0421` |
| `die_x` | integer | 예 | Die X 좌표 |
| `die_y` | integer | 예 | Die Y 좌표 |
| `status` | `PASS` / `FAIL` / `INACTIVE` | 예 | 전기적 검사 결과 |
| `bin` | integer | 아니오 | 선택 hard-bin 코드 |

- `GOOD`, `OK`, `P`는 `PASS`로, `BAD`, `F`는 `FAIL`로, `NA`, `N/A`는 `INACTIVE`로 정규화됩니다. `wafer_id`의 선행 0을 보존합니다. 빈 ID, 중복 좌표(동일 웨이퍼), 유효하지 않은 좌표와 Bin은 거부합니다.
- `bin` 열 또는 개별 값이 없으면 API는 `null`을 반환하며 화면에는 **Unassigned**로 표시합니다. 실제 `0`과 구별됩니다. 모든 Bin이 비어 있으면 상태 모드만 활성화됩니다.
- 파일은 최대 20 MB, 500,000행입니다. 초과 시 일부 데이터로 분석하지 않고 HTTP 413을 반환합니다. [데모 파일](sample_data/wafer_demo.csv)은 `/api/demo/csv`에서도 받을 수 있습니다.

## 로컬 실행

터미널 1 — 백엔드:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python -m uvicorn backend.main:app --reload --port 8000
```

터미널 2 — 프론트엔드:

```powershell
pnpm install
pnpm dev
```

브라우저에서 `http://127.0.0.1:5173`을 엽니다. 프론트엔드는 `/api` 요청을 `http://127.0.0.1:8000`으로 프록시합니다.

## API

- `GET /api/health` — 백엔드 상태
- `GET /api/demo` — 4장 웨이퍼 데모 분석 결과
- `GET /api/demo/csv` — 재현 가능한 데모 CSV
- `POST /api/analyze` — `multipart/form-data`의 `file` 필드로 CSV 업로드

## 테스트

Python 3.12, Node.js 22.18 이상에서 실행합니다. 프론트엔드 단위 테스트는 Node의 TypeScript 지원을 사용합니다.

```powershell
python -m unittest backend.test_main -v
pnpm test
pnpm build
```

업로드 실패 시 기존 결과를 유지하고 오류를 표시합니다. 예제 데이터는 `DEMO MODE`, 서버 연결이 끊긴 로컬 미리보기는 `Backend unavailable`로 구분합니다. 로컬 미리보기에서는 규칙 점수와 구역 통계를 생성하지 않으며 분석 CSV 저장을 비활성화합니다.

## 배포 준비: Render + Vercel

배포 구성 파일은 저장소 루트의 [`render.yaml`](render.yaml)과 [`vercel.json`](vercel.json)입니다. GitHub 저장소에서 각각 서비스를 가져와야 하며, 계정 로그인과 최초 배포 승인 단계는 사용자가 직접 진행해야 합니다.

### 1. Render에 FastAPI 배포

Render에서 `New` → `Web Service`를 선택하고 이 GitHub 저장소의 `main` 브랜치를 연결합니다. Blueprint를 사용하면 `render.yaml`을 기준으로 설정할 수 있습니다. 수동 설정 시 다음 값을 사용합니다.

- Root Directory: `backend`
- Runtime: `Python`
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health Check Path: `/api/health`
- `FRONTEND_ORIGINS`: 실제 Vercel 주소(예: `https://wafer-defect-dashboard.vercel.app`)

배포가 끝나면 Render URL의 `https://...onrender.com/api/health`가 `{"status":"ok", ...}`를 반환하는지 확인합니다. Render Free 플랜은 유휴 시 sleep/cold start가 발생할 수 있습니다.

### 2. Vercel에 React/Vite 배포

Vercel에서 `Add New Project` → GitHub 저장소를 선택하고 `main` 브랜치를 연결합니다. `vercel.json`이 설치·빌드·정적 출력·SPA 새로고침 rewrite를 정의합니다. 프로젝트 환경변수에 다음을 추가합니다.

- `VITE_API_BASE`: Render에서 발급된 API URL, 예: `https://wafer-defect-dashboard-api.onrender.com`

환경변수를 저장한 뒤 Vercel을 재배포하면 CSV 업로드와 데모/분석 요청이 Render API로 전달됩니다. Vercel Preview URL을 함께 사용할 경우 Render의 `FRONTEND_ORIGINS`에 쉼표로 구분해 추가할 수 있습니다.

### 배포 순서와 검증

Render URL을 먼저 확보한 뒤 Vercel의 `VITE_API_BASE`에 넣고, 생성된 Vercel URL을 다시 Render의 `FRONTEND_ORIGINS`에 넣는 순서가 안전합니다. 이후 `/api/health`, 데모 모드, `sample_data/wafer_demo.csv` 업로드, 다중 wafer 전환, 통계 CSV 다운로드를 점검합니다. 실제 백엔드 연결이 끊기면 프론트엔드는 결과를 실제 업로드 분석으로 위장하지 않고 `DEMO MODE`와 `Backend unavailable`을 표시합니다.

## Wafermap 오픈소스 라이선스 검토

참고한 [`wafertools/wafermap`](https://github.com/wafertools/wafermap)는 GitHub README와 npm 패키지 기준 MIT 라이선스입니다. 상업·비공개 제품에서도 사용·수정·재배포할 수 있고, 저작권 고지를 유지해야 합니다. 라이브러리는 React 등에서 쓸 수 있는 pure ES module이며 zoom/pan, tooltip, die selection, spatial analysis, lot view를 제공합니다.

이번 첫 릴리스는 사용자가 지정한 Plotly 시각화 스택과 FastAPI 분석 API를 우선 통합했고, 현재 요구한 PASS/FAIL/INACTIVE map과 상호작용을 Plotly로 충족했습니다. 따라서 wafermap 패키지를 중복으로 넣지 않았습니다. 이후 WM-811K, hard-bin/soft-bin, STDF, reticle overlay가 필요해지면 `@wafertools/wafermap`의 MIT 고지를 포함해 `frontend/map-adapter` 계층으로 교체할 수 있도록 현재 `WaferMap` 컴포넌트를 독립시켜 두었습니다.

## 향후 불량 패턴 분류 모델 연결 지점

`backend/main.py`의 `analyze_frame()` 반환값에 `pattern_engine` 메타데이터와 `patterns[].source`가 있습니다. WM-811K 또는 사내 라벨 데이터 기반 모델을 붙일 때 `ai_status`를 활성화하고, rule engine 결과와 별도의 `model_predictions` 배열을 반환하면 UI에서 두 결과를 혼동 없이 비교할 수 있습니다. FastAPI endpoint는 이미 wafer 단위 `wafers` 배열을 반환하므로 batch inference 추가도 가능합니다.

## 레퍼런스에서 가져온 원칙

- Wafermap Showcase의 die-level hover, zoom/pan, 업로드 후 컬럼 계약, lot 비교 흐름
- Yieldsight의 KPI 중심 분석 콘솔, 업로드 → 분석 → 행동의 정보 구조
- MAPx의 radial zone, cluster/scratch/edge signature, wafer-to-wafer 비교와 rule/AI 결과 분리

화면과 코드는 위 흐름을 참고해 새로 구성했으며, 원본 사이트의 레이아웃이나 자산을 복제하지 않았습니다.
