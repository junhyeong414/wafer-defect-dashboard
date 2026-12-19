# WaferIQ · Yield Investigation

## Investigation Summary

- 조사 대상 · lot5-W1
- 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614
- 규칙 신호는 공간 분포를 요약하며 원본 패턴 라벨과 다를 수 있습니다.
- 배치가 다른 웨이퍼를 X,Y로만 겹쳤습니다. 물리적 위치 일치 여부는 확인 불가합니다.

## Key Findings

- \[1\] 전체 4장 · 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614
- \[2\] lot5-W1 · Unassigned · FAIL 335/335 · 100.0% · 누적 100.0%
- \[3\] lot5-W1 · Edge ring · 규칙 점수 74/100 (AI 확률 아님)
- \[4\] 전체 4장 · 같은 좌표에서 두 번 이상 FAIL · 136곳 (상위 8곳 표시) · (0, 20) · FAIL 3/4장 · 75.0% · 배치 불일치

## Evidence

CSV · wm811k\_sample.csv

### 1. rank\_wafers\_by\_yield · 전체 4장

- 최저 수율 · lot5-W1 · 수율 86.4% · 검사 2460 · PASS 2125 · FAIL 335 · 불량률 13.6% · INACTIVE 614
- lot2-W20 · 수율 87.2% · 검사 2460 · PASS 2145 · FAIL 315 · 불량률 12.8% · INACTIVE 614
- lot6-W10 · 수율 91.6% · 검사 2460 · PASS 2254 · FAIL 206 · 불량률 8.4% · INACTIVE 614
- lot1-W1 · 수율 94.8% · 검사 1683 · PASS 1595 · FAIL 88 · 불량률 5.2% · INACTIVE 477

### 2. analyze\_bin\_pareto · lot5-W1

- Unassigned · FAIL 335/335 · 100.0% · 누적 100.0%
- Bin 미지정 335개 · 검사 유형 확인 불가

### 3. analyze\_spatial\_patterns · lot5-W1

- Edge ring · 규칙 점수 74/100 (AI 확률 아님)
- Localized cluster · 규칙 점수 39/100 (AI 확률 아님)
- Scratch / line · 규칙 점수 12/100 (AI 확률 아님)
- Center cluster · 규칙 점수 3/100 (AI 확률 아님)

### 4. analyze\_stacked\_wafer · 전체 4장

- 같은 좌표에서 두 번 이상 FAIL · 136곳 (상위 8곳 표시)
- 좌표 배치 불일치 · 원점, 방향, Die 간격 확인 필요
- (0, 20) · FAIL 3/4장 · 75.0%
- (1, 18) · FAIL 3/4장 · 75.0%
- (3, 13) · FAIL 3/4장 · 75.0%
- (18, 1) · FAIL 3/4장 · 75.0%
- (39, 1) · FAIL 3/3장 · 100.0%
- (45, 4) · FAIL 3/3장 · 100.0%
- (45, 31) · FAIL 3/4장 · 75.0%
- (45, 48) · FAIL 3/3장 · 100.0%

## Possible Causes / Hypotheses · 미확인 가설

- 검사 항목별 차이 또는 판정 조건의 영향
- 공간별 공정 편차 가능성
- 공통 공정 경로 또는 장비 이력의 영향
- 전기적 이상과 물리적 결함의 연관 가능성

원인 확인 불가 · 장비·챔버 이력, 공정 조건, 실제 검사 항목과 측정값은 현재 분석에 포함되지 않습니다.

## Recommended Engineering Checks

- Bin 코드표와 검사 프로그램 버전을 대조하고 해당 항목의 측정값과 판정 한계를 확인하세요.
- 동일 좌표의 두께·CD 등 공정 계측 맵을 확보해 정상 웨이퍼와 비교하세요.
- Lot 이동 기록과 장비·챔버 이력을 확보해 정상군과 불량군의 공통 경로를 비교하세요.
- 재현되는 불량과 정상 대조 Die를 확보해 EFA를 진행하고 필요하면 PFA를 검토하세요.
