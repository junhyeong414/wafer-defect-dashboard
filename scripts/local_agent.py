"""Windows launcher. Files are cached locally and never fetched during start."""
import hashlib
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work' / 'llm'
RUNTIME = CACHE / 'llama13504'
ARCHIVE = CACHE / 'server.zip'
MODEL = CACHE / 'qwen4.gguf'
SERVER = RUNTIME / 'llama-server.exe'
ZIP_URL = 'https://github.com/ggml-org/llama.cpp/releases/download/b13504/llama-b13504-bin-win-cpu-x64.zip'
ZIP_SHA = 'f8647c89d4667cfcde779ac2b748cf200972604cb6e3ecda672c04af958f2226'
GGUF_URL = ('https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/'
            'a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf')
GGUF_SHA = '3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
HOST = '127.0.0.1'
STATE = ROOT / 'work' / 'local-agent'
STOP = STATE / 'stop'
RUN = STATE / 'running'


def verify(path, expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise RuntimeError(f'SHA-256 불일치. 파일을 별도로 백업하고 설치를 다시 실행하세요. {path}')


def asset(path, url, sha, install):
    if not path.exists():
        if not install:
            raise RuntimeError(f'{path.name} 없음. setup-local-agent.ps1을 먼저 실행하세요.')
        print(f'{path.name} 다운로드 중... {url}')
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            partial = Path(tmp) / path.name
            with urllib.request.urlopen(url, timeout=90) as response, partial.open('xb') as out:
                if not response.url.startswith('https://'):
                    raise RuntimeError('HTTPS 다운로드가 필요합니다.')
                shutil.copyfileobj(response, out, 1024 * 1024)
            verify(partial, sha)
            partial.rename(path)  # Windows refuses to replace an existing destination.
    else:
        verify(path, sha)
    print(f'{path.name} SHA-256 OK')


def prepare(install):
    CACHE.mkdir(parents=True, exist_ok=True)
    asset(ARCHIVE, ZIP_URL, ZIP_SHA, install)
    with zipfile.ZipFile(ARCHIVE) as archive:
        if install and not RUNTIME.exists():
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                unpacked = Path(tmp) / 'runtime'
                archive.extractall(unpacked)
                unpacked.rename(RUNTIME)
        for name in archive.namelist():
            if name == SERVER.name or name.lower().endswith('.dll'):
                dest = RUNTIME / name
                if not dest.is_file():
                    raise RuntimeError(f'{dest} 누락. 기존 runtime 폴더를 백업 후 다시 설치하세요.')
                with archive.open(name) as source:
                    verify(dest, hashlib.file_digest(source, 'sha256').hexdigest())
    asset(MODEL, GGUF_URL, GGUF_SHA, install)


def local_env():
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ('AGENT_', 'OPENAI_', 'RENDER', 'VITE_', 'LLAMA_ARG_', 'LLAMA_API_KEY', 'NODE_ENV'))}
    env.update(AGENT_PROVIDER='local', LOCAL_MODEL='qwen', PYTHONUTF8='1',
               FRONTEND_ORIGINS='http://localhost:5173,http://127.0.0.1:5173')
    return env


def terminate(children):
    for label, proc in reversed(children):
        if proc.poll() is None:
            # Include the real interpreter below Windows' .venv python.exe shim.
            subprocess.run(['taskkill.exe', '/PID', str(proc.pid), '/T', '/F'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc.wait(timeout=10)
        print(f'{label} 종료')


def serve(client, children, out_dir):
    import httpx

    def launch(label, argv, url, timeout):
        print(f'{label} 시작 중...')
        log = STATE / (label + '.log')
        with log.open('wb') as stream:
            proc = subprocess.Popen(argv, cwd=ROOT, env=local_env(), stdin=subprocess.DEVNULL,
                                    stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        children.append((label, proc))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if STOP.exists():
                raise KeyboardInterrupt
            if proc.poll() is not None:
                raise RuntimeError(f'{label} 시작 실패. 로그 확인 {log}')
            try:
                response = client.get(url, timeout=2)
                if response.status_code == 200:
                    return response
            except (OSError, httpx.RequestError):
                pass
            time.sleep(.5)
        raise RuntimeError(f'{label} 준비 시간 초과. 로그 확인 {log}')

    llm = f'http://{HOST}:8089'
    api = f'http://{HOST}:8000'
    web = f'http://{HOST}:5173'
    launch('Qwen', [SERVER, '-m', MODEL, '--host', HOST, '--port', '8089', '-c', '8192',
                    '-np', '1', '-t', str(min(os.cpu_count() or 4, 6)), '--jinja',
                    '-a', 'qwen', '--log-disable'], llm + '/health', 180)
    print('Qwen3-4B-Instruct-2507 Q4_K_M 응답 검사 중...')
    answer = client.post(llm + '/v1/chat/completions', timeout=120, json={
        'model': 'qwen', 'messages': [{'role': 'user', 'content': 'Say OK'}],
        'max_tokens': 3, 'temperature': 0,
    }).raise_for_status().json()
    if not answer['choices'][0]['message']['content'].strip():
        raise RuntimeError('Qwen 응답 없음')
    print('Qwen 응답 OK')
    health = launch('FastAPI', [sys.executable, '-m', 'uvicorn', 'backend.main:app',
                                '--host', HOST, '--port', '8000', '--no-access-log'], api + '/api/health', 90)
    if health.json().get('status') != 'ok':
        raise RuntimeError('FastAPI 상태 오류')
    config = client.get(api + '/api/agent/status').raise_for_status().json()
    if not (config['enabled'] and config['provider'] == 'local' and config['model'] == 'qwen'
            and not config['access_required']):
        raise RuntimeError('FastAPI 로컬 에이전트 설정 오류')
    print('FastAPI local / qwen OK')
    home = launch('WaferIQ', ['node.exe', 'scripts/local-ui.mjs', out_dir], web, 180)
    if ('id="root"' not in home.text or
            client.get(web + '/api/agent/status').raise_for_status().json() != config):
        raise RuntimeError('WaferIQ 로컬 API 연결 실패')
    print('WaferIQ 준비 완료  http://localhost:5173  (http://127.0.0.1:5173)')
    print('종료하려면 Ctrl+C 또는 다른 PowerShell에서 start-local-agent.ps1 -Stop')
    monitored = dict(children)
    while not STOP.exists():
        for label, child in list(monitored.items()):
            if child.poll() is not None:
                print(f'{label} 종료 감지. {STATE} 로그를 확인하고 스크립트를 종료 후 재시작하세요.')
                del monitored[label]
                if label == 'WaferIQ':
                    raise RuntimeError('프론트엔드 중단')
        time.sleep(.5)


def start():
    if not shutil.which('node.exe') or not (ROOT / 'node_modules' / 'vite').exists():
        raise RuntimeError('Node.js 또는 Vite 없음. setup-local-agent.ps1을 먼저 실행하세요.')
    import httpx
    for name, port in [('Qwen', 8089), ('FastAPI', 8000), ('WaferIQ', 5173)]:
        with socket.socket() as sock:
            sock.settimeout(.5)
            if sock.connect_ex((HOST, port)) == 0:
                raise RuntimeError(f'{name} 포트 {port} 사용 중. 기존 서버를 먼저 종료하세요.')
    prepare(False)
    STATE.mkdir(parents=True, exist_ok=True)
    children = []
    STOP.unlink(missing_ok=True)
    RUN.write_text(str(os.getpid()))
    try:
        with tempfile.TemporaryDirectory(dir=STATE) as dist, httpx.Client(trust_env=False) as client:
            try:
                serve(client, children, dist)
            finally:
                terminate(children)
    finally:
        RUN.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)


def stop():
    if not RUN.exists():
        print('이 스크립트로 실행 중인 WaferIQ가 없습니다.')
        return
    STOP.touch()
    for _ in range(60):
        if not RUN.exists():
            print('WaferIQ 종료 완료')
            return
        time.sleep(.5)
    raise RuntimeError('종료 확인 시간 초과. 실행 중인 PowerShell과 포트 상태를 확인하세요.')


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['setup']:
            prepare(True)
        elif sys.argv[1:] == ['start']:
            start()
        elif sys.argv[1:] == ['stop']:
            stop()
        else:
            sys.exit('Expected setup, start or stop')
    except KeyboardInterrupt:
        print('WaferIQ 실행 중단')
    except Exception as exc:
        sys.exit(f'WaferIQ 오류 ({type(exc).__name__}) {exc}')
