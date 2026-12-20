# WaferIQ · Windows 로컬 Qwen 실행 안내

개인 PC에서 CSV와 질문을 처리합니다. 설치할 때만 런타임, 모델 및 패키지 다운로드에 인터넷을 사용합니다. 실행 스크립트에는 API 키나 시연 코드가 필요 없습니다. 기존 배포용 환경 파일은 수정하지 않습니다.

## 처음 설치

1. Windows x64에서 Node.js 22.18 이상과 npm, Python 3.12 x64 또는 uv를 준비합니다. 기존 가상환경은 Python 3.11 또는 3.12 x64를 지원합니다. 설치 파일과 추론에 필요한 여유 저장 공간 및 메모리를 확보하세요. GGUF 하나의 크기는 약 2.50 GB입니다.
2. 프로젝트 폴더에서 PowerShell을 엽니다. 이 문서의 명령은 Windows PowerShell 5.1에서 실행할 수 있습니다.
3. 아래 설치 명령을 한 번 실행합니다. 실행 정책 옵션은 해당 명령에만 적용됩니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup-local-agent.ps1
```

기존 `.venv`를 우선 사용하고, 없을 때 uv, py 또는 python으로 생성합니다. Python 패키지는 `backend/requirements.txt`, 프론트엔드는 `pnpm-lock.yaml`을 따릅니다. pnpm이 없으면 npm으로 pnpm 11.25.0을 임시 실행합니다.

## 시작과 종료

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-local-agent.ps1
```

처음부터 다시 시작할 때는 모델 해시 확인과 로컬 UI 빌드에 시간이 걸립니다. **WaferIQ 준비 완료**가 출력되면 [로컬 대시보드](http://localhost:5173)를 엽니다. 창을 열어 두세요. 브라우저의 [모델 설정](http://localhost:5173/api/agent/status)에서 `local`, `qwen`, `enabled=true`를 확인할 수 있습니다. 이 응답은 설정 확인용입니다. 실행 스크립트가 별도로 모델에 짧은 생성 요청을 보내 정상 응답을 확인합니다.

1. **Upload CSV**로 `sample_data/wm811k_sample.csv` 파일을 선택합니다. Python 분석 완료가 표시될 때까지 기다립니다.
2. **AI Yield Agent**를 열어 `local · qwen`과 선택 범위를 확인합니다. 표본 전체를 비교하려면 전체 Lot을 선택합니다.
3. “가장 수율이 낮은 웨이퍼를 종합 조사하고 엔지니어가 확인해야 할 항목을 정리해 줘.”를 입력 후 전송합니다.
4. 완료된 도구를 펼쳐 입력 범위와 집계를 확인합니다. 조사 완료 후 **보고서 복사**, **Markdown 저장**, **lot5-W1 지도**를 사용할 수 있습니다. 파일을 교체하거나 새로고침하면 대화가 초기화되므로 먼저 저장하세요.

종료할 때는 실행한 창에서 Ctrl+C를 누르거나, 같은 프로젝트 폴더에서 다른 PowerShell을 열고 아래 명령을 실행합니다. 브라우저를 닫아도 서버는 계속 실행됩니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-local-agent.ps1 -Stop
```

## 연결과 데이터 처리

- `127.0.0.1:8089`에서 llama-server가 CPU로 Qwen3-4B-Instruct-2507 Q4_K_M을 실행합니다. 컨텍스트는 8,192, 동시 슬롯은 1개입니다. 로컬 API는 llama.cpp의 Chat Completions 형식을 사용합니다.
- `127.0.0.1:8000`에서 실행하는 FastAPI에만 필요한 모델 설정을 실행 시 전달합니다. 자식 프로세스에서 클라우드 키와 배포 설정을 제외하고 `AGENT_PROVIDER=local`, `LOCAL_MODEL=qwen`을 지정합니다. 로컬 모델 오류 시 외부 모델로 전환하지 않습니다.
- `127.0.0.1:5173`의 Vite preview가 임시 빌드를 제공하고 `/api` 요청을 위 FastAPI로 보냅니다. 운영용 .env, 원격 폰트, 기존 dist를 사용하지 않습니다. 로컬 사용자 인증은 없으므로 포트 공유와 외부 공개를 피하세요.
- 모델은 질문, 대상 ID 및 요약된 도구 결과로 다음 함수를 요청합니다. Python은 등록된 여섯 함수와 조사 범위, 대상 ID, 중복 호출 및 종료 조건을 확인합니다. 명시된 분석 요청에 맞춰 후보를 제한하며 모델의 유효한 호출이 있어야 계산합니다. Python이 계산한 근거에서 Qwen이 우선순위와 확인 항목을 선택하고 코드가 참조를 검증해 보고서를 조립합니다.
- WM-811K 표본의 패턴 라벨은 규칙 신호와 다를 수 있습니다. Bin 미지정과 Bin 0은 구분됩니다. 반복 좌표는 같은 X,Y에서 FAIL이 두 번 이상인 위치입니다. 누락 좌표와 INACTIVE는 분모에서 제외합니다. 제품, 방향, 원점 및 간격 검증 없이 공정 원인을 판정할 수 없습니다.
- 기존 배포 설정과 개발 명령은 [기존 안내](yield-agent.md)를 참고하세요. 여기서는 두 PowerShell 스크립트만 사용하면 됩니다.

## 다운로드 파일과 복구

설치 스크립트는 검증한 파일만 사용합니다. 네트워크 제한이 있으면 아래 링크에서 받아 지정한 이름으로 저장하고 설치를 다시 실행하세요. 해시가 다른 기존 파일은 자동으로 덮어쓰지 않습니다.

| 파일 | 출처 | SHA-256 |
|---|---|---|
| `work/llm/server.zip` | [llama.cpp b13504 Windows CPU x64](https://github.com/ggml-org/llama.cpp/releases/download/b13504/llama-b13504-bin-win-cpu-x64.zip) | `f8647c89d4667cfcde779ac2b748cf200972604cb6e3ecda672c04af958f2226` |
| `work/llm/qwen4.gguf` | [Unsloth Q4_K_M 변환본](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) · [원본 Qwen](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |

- **포트 사용 중**이면 이미 열린 [대시보드](http://localhost:5173)를 먼저 확인하세요. 이 스크립트로 실행한 서버는 `-Stop`으로 종료 후 재시작할 수 있습니다. 직접 실행한 개발 서버는 해당 터미널에서 종료하세요.
- **SHA-256 오류**는 해당 파일 또는 `work/llm/llama13504` 폴더를 별도 위치에 백업한 뒤 재설치하세요. 매번 실행할 때 실행 파일과 DLL을 확인하므로 ZIP도 보관합니다.
- **Python 실행 오류**는 기존 가상환경의 원본 인터프리터가 사라지지 않았는지 확인하세요. 손상된 .venv를 백업한 뒤 설치 명령으로 재생성합니다.
- **모델 또는 서버 오류**는 `work/local-agent/`의 서비스별 로그와 시작 창을 확인하세요. 질문이나 모델 출력을 남기지 않기 위해 llama-server 로깅은 꺼져 있으므로 Qwen.log가 비어 있을 수 있습니다. 세션 유효시간은 30분입니다. 서버 재시작이나 세션 만료 후 CSV를 다시 업로드하세요.
- **지연 또는 한도 오류**가 표시되면 한 번에 한 조사만 실행하고, 질문을 좁히거나 범위를 줄여 다시 시도하세요. 로컬 호출당 제한은 120초, 전체 조사 제한은 300초, 프로세스당 한 시간에 모델 요청 60회입니다. 복합 질문 하나에 여러 호출이 필요합니다. 응답 한도 초과 시 같은 근거로 한 번 더 선택을 요청합니다.
- **자동 복사 차단** 시 화면에 선택된 Markdown을 Ctrl+C로 복사하거나 파일을 저장하세요.

## 검증 재현

로컬 스크립트가 준비된 상태에서 별도 PowerShell로 실행합니다. 실모델 테스트 중 다른 질문을 보내면 한 슬롯을 공유해 지연될 수 있습니다.

```powershell
pnpm.cmd test
pnpm.cmd build
.\.venv\Scripts\python.exe -m unittest backend.test_main backend.test_agent backend.test_yield_tools -v
.\.venv\Scripts\python.exe -m unittest tests.test_local_agent -v
$env:RUN_LOCAL_LLM='1'
$env:AGENT_PROVIDER='local'
$env:LOCAL_MODEL='qwen'
$env:AGENT_ACCESS_CODES=''
$env:RENDER=''
.\.venv\Scripts\python.exe -X utf8 -m unittest tests.test_system -v
```

pnpm이 PATH에 없다면 `pnpm.cmd` 대신 `npm.cmd exec --yes --package=pnpm@11.25.0 -- pnpm`을 사용하세요. `RUN_LOCAL_LLM`을 설정하지 않으면 모델 테스트가 건너뛰어집니다. [실행 기록](local-verification.md)에서 실제 모델과 모의 테스트를 구분했습니다.
