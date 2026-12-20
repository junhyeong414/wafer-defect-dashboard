# WaferIQ 시연 환경과 검증 절차

이 문서는 `codex/wafer-yield-agent` 브랜치용입니다. [이전 로컬 시연과 도구 계약](yield-agent.md)도 참고하세요. **공개 운영은 보류**합니다. 표본을 사용한 제한적 시연을 목표로 합니다.

## 테스트 환경

- [Vercel 브랜치 Preview](https://wafer-defect-dashboard-git-codex-wafer-yield-agent-junhyeong414.vercel.app)는 Vercel 인증을 유지합니다. 다른 배포별 임시 URL에서는 CORS가 차단될 수 있습니다. Preview 초대 권한과 AI 시연 코드는 별개입니다.
- [Render Staging](https://dashboard.render.com/web/srv-dcjad0mc6qcc73ar2fng)은 Singapore Free 서비스 `waferiq-agent-staging`입니다. 자동 배포는 껐습니다. 백엔드를 수정하면 이 서비스의 Manual Deploy에서 브랜치와 커밋을 확인한 뒤 배포하세요. 운영 서비스와 구분하세요.
- [Health](https://waferiq-agent-staging.onrender.com/api/health)는 서버 응답, [Agent status](https://waferiq-agent-staging.onrender.com/api/agent/status)는 구성 상태만 확인합니다. 둘 다 OpenAI 인증 성공을 보증하지 않습니다.
- [Render Free](https://render.com/docs/free)는 유휴 중단과 재시작이 발생할 수 있고 무료 사용 시간이 워크스페이스에서 공유됩니다. 시연 전에 Health를 확인하고 CSV 원본을 보관하세요. 시연 종료 후에는 Staging을 일시 중지할 수 있습니다.

## 환경변수와 배포 순서

1. Vercel 프로젝트의 **Settings → Environment Variables**에서 `VITE_API_BASE=https://waferiq-agent-staging.onrender.com`을 **Preview → codex/wafer-yield-agent**에만 지정합니다. 현재 브랜치에는 설정돼 있습니다. 경로와 `/api`는 붙이지 않습니다. 변경하면 [새 Preview 빌드](https://vercel.com/docs/environment-variables)가 필요합니다. [vercel.json](../vercel.json)의 Vite 빌드는 `pnpm install --frozen-lockfile`, `pnpm build`, `dist` 출력과 SPA rewrite를 사용합니다. 로컬 개발에서는 빈 값으로 Vite 프록시를 이용합니다.
2. Render Staging은 Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1`, Health Check `/api/health`를 사용합니다. **Environment → Edit**에서 다음 일반 변수를 확인합니다. 운영 서비스의 설정을 덮어쓰지 마세요.

| 변수 | Staging 값 |
| --- | --- |
| PYTHON_VERSION | `3.12.14` |
| FRONTEND_ORIGINS | `https://wafer-defect-dashboard-git-codex-wafer-yield-agent-junhyeong414.vercel.app` |
| AGENT_PROVIDER | `openai` |
| OPENAI_MODEL | `gpt-5.4-mini` |
| AGENT_DAILY_BUDGET_CENTS | `100` |

3. 실제 OpenAI 호출이 승인된 경우에만 [Render Staging 환경변수](https://render.com/docs/configure-environment-variables)에 두 비밀값을 직접 입력합니다. `OPENAI_API_KEY`에는 별도 OpenAI 프로젝트 키, `AGENT_ACCESS_CODES`에는 1~50명의 서로 다른 개인 코드를 쉼표로 연결해 입력합니다. 개인 코드는 32~128자의 영문·숫자·하이픈·밑줄로 구성하고 `sk-`로 시작하지 않도록 합니다. 개인용 터미널에서 참가자마다 `python -c "import secrets; print(secrets.token_urlsafe(32))"`를 실행해 각각 생성할 수 있습니다. 각 참가자에게 본인 코드만 안전하게 전달하세요. 서버 키와 코드 목록은 Git, Vercel, 채팅, 로그, 보고서에 남기지 마세요.
4. Render에서 **Save and deploy** 후 Health 응답과 Agent status의 `enabled`, `access_required`가 모두 true인지 확인합니다. 브라우저를 새로고침하고 개인 코드로 연결해 표본 CSV로 검증하세요. 브라우저에는 OpenAI 키를 입력하지 않습니다. 코드가 없거나 서버 키가 없으면 OpenAI 조사가 꺼지고 일반 분석은 계속 가능합니다. Render에서는 로컬 모델이 비활성화됩니다.
5. 세션 만료 또는 서버 재시작 시 파일을 다시 올리거나 데모를 다시 불러옵니다. 새로고침 후 개인 코드도 다시 입력합니다. 이전 채팅과 세션은 복구되지 않습니다.

## 사용 제한 및 데이터 처리

- [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) 또는 [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4)만 비용표에 있습니다. 기본 mini는 [Chat Completions 함수 호출](https://developers.openai.com/api/docs/guides/function-calling?api-mode=chat)과 구조화 출력을 사용합니다. 질문과 웨이퍼·Lot 식별 정보, 도구 결과 요약이 외부 모델로 전송될 수 있습니다. 원본 CSV는 FastAPI가 처리합니다. 외부 전송 승인을 받지 않은 제조 자료는 사용하지 마세요.
- 개인 코드로 인증한 세션은 해당 코드에 귀속됩니다. 생성 후 30분, 최근 12개, 합계 60만 Die 한도입니다. 단일 프로세스에서 개인당 동시 조사 1개, 전체 2개, 시간당 모델 호출 20회와 전체 60회를 제한합니다. 조사당 분석 도구는 최대 8회입니다. 중간 오류가 나면 완료된 단계만 남깁니다.
- OpenAI 요청마다 재시도와 실패를 포함해 입력 32,000토큰과 출력 900토큰 비용을 미리 계산합니다. mini 표준 단가 기준 1회 약 0.02805달러로 100센트 설정이면 24시간 동안 최대 35회입니다. 한 질문에 여러 번 호출할 수 있습니다. 요금이 바뀌면 [비용표](../backend/access.py)를 재검토하세요. **추정 예산은 결제 차단을 보장하지 않습니다.** 서버 재시작 시 한도가 초기화됩니다. 단일 워커를 유지하고 OpenAI 프로젝트 사용량을 별도로 확인하세요.
- 일반 CSV 분석은 공개됩니다. 20MB·50만 행까지 허용하고 한 번에 한 파일을 처리합니다. 동시 요청 거절, CORS 및 개인 코드만으로는 공개 서비스의 지속적인 오남용을 막기 어렵습니다. 공개 전에는 영속적인 사용자별·전체 사용량 제어, 인증 및 접근 회수, 일반 API 트래픽 제한과 부하 검증이 필요합니다.

## 회귀 검증 기록

`pnpm test` 17건, `python -m unittest backend.test_main backend.test_agent backend.test_yield_tools -v` 63건, `RUN_LOCAL_LLM=1`로 `python -m unittest tests.test_system -v` 7건을 통과했습니다. 시스템 테스트는 별도 로컬 llama.cpp 서버가 필요합니다. `pnpm build`와 새 디렉터리에서 잠금 파일 설치 후 빌드에 성공했습니다. JS는 약 1.87MB로 대형 청크 경고가 남습니다.

Render Staging에서 실제 업로드한 파일의 전체 합계입니다. 시간은 Preview 출처 설정 후 한 차례 관측한 왕복 시간이며 성능 보장값이 아닙니다.

| CSV | 출처 | 웨이퍼 | PASS | FAIL | INACTIVE | 시간 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| wafer_overlap | 합성 | 4 | 15 | 11 | 4 | 538ms |
| wafer_bins | 합성 | 8 | 10 | 9 | 3 | 809ms |
| wafer_lots_synthetic | 합성 | 5 | 3 | 4 | 3 | 406ms |
| wm811k_sample | WM-811K 공개 표본 | 4 | 8,119 | 944 | 2,319 | 1,132ms |

실제 모델 검증은 로컬 Qwen3-4B-Instruct-2507 Q4_K_M으로 진행했습니다. OpenAI는 모의 응답과 설정 검증만 수행했습니다. 다음을 실제 OpenAI로 다시 확인하기 전에는 클라우드 AI 시연을 완료로 판정하지 않습니다.

1. WM 표본에서 “수율이 가장 낮은 웨이퍼를 찾아줘.”를 실행합니다. 순위 도구 결과는 lot5-W1, PASS 2,125, FAIL 335, 수율 86.4%입니다.
2. wafer_overlap의 A에서 “현재 웨이퍼의 주요 불량 Bin과 공간적 불량 패턴을 분석해 줘.”를 실행합니다. Pareto와 공간 분석의 대상은 모두 A입니다. FAIL 4개 중 Bin 7이 2개, Bin 0과 미지정이 각 1개입니다.
3. WM 표본 전체에서 “수율이 가장 낮은 웨이퍼를 찾아서 주요 불량 Bin, 공간 불량 패턴, 반복 불량 위치를 분석하고 엔지니어가 추가로 확인해야 할 사항까지 정리해 줘.”를 실행합니다. 순위 → lot5-W1 Pareto → 같은 웨이퍼 공간 분석 → 선택 범위 중첩을 확인합니다. 전기적 Bin은 없고 반복 좌표는 136개입니다. 혼합 Lot과 배치 차이를 표시해야 합니다. 규칙 점수는 확률이 아니며 이 표본에서 규칙과 전문가 라벨 일치는 4장 중 1장입니다.
4. Lot 범위를 좁혀 다시 조사하고 단계별 NDJSON 도착, 최종 보고서, 복사, Markdown, 지도 이동, CSV 교체 시 초기화, 오류 후 재시도를 확인합니다. 실제 Cloud 스트리밍과 OpenAI 지연 시간은 아직 검증되지 않았습니다.
