"""TaeyulBot PC 로컬 실행기.

오너 PC에서 실행한다. 서버(VM)의 127.0.0.1 전용 허브에 SSH 터널로 접속해, 이 파일 옆
commands.json 허용 목록에 있는 명령만 실행하고 결과를 돌려준다. 서버는 명령 이름과
(허용된 경우) 인자 하나만 보낼 수 있으며, 실제 argv·작업 폴더는 이 PC 설정에만 있다.

사용법 (PC, PowerShell):
    ssh -N -L 8765:127.0.0.1:8765 taeyulbot          # 터미널 1: 터널 유지
    $env:RUNNER_TOKEN = "<서버 .env와 같은 값>"
    python runner/pc_runner.py                        # 터미널 2: 실행기
"""
import asyncio
import json
import logging
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

import aiohttp

log = logging.getLogger("pc_runner")

CONFIG_PATH = Path(__file__).with_name("commands.json")
DEFAULT_URL = "ws://127.0.0.1:8765/runner"
MAX_OUTPUT_CHARS = 3500
DEFAULT_TIMEOUT = 120
MAX_TIMEOUT = 180  # 서버 허브는 200초까지 기다린다(runner_hub.RUN_TIMEOUT)
_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# 인자 기본 허용: 영문·숫자·한글·_ 로 시작, 이후 . - 허용. 공백·셸 메타문자·옵션(-)·경로(/ \\ :)·.. 차단.
# 경로가 필요한 명령은 commands.json에 더 좁은 arg_pattern을 직접 적는다.
DEFAULT_ARG_PATTERN = r"^(?!.*\.\.)[A-Za-z0-9가-힣_][A-Za-z0-9가-힣_.-]{0,99}$"
# 서버가 이 코드로 닫으면 재접속하지 않는다(토큰 불일치·다른 실행기로 교체).
FATAL_CLOSE_CODES = {4401, 4409}

_REDACT_PATTERNS = [
    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{8,}"),
    # KEY=value, KEY: value, "key": "value" (따옴표 값은 공백 포함 전체)
    re.compile(
        r"(?i)\b([A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|APIKEY|PRIVATE_KEY|CREDENTIAL)[A-Z0-9_]*)"
        r"[\"']?\s*[=:]\s*(?:\"[^\"]*\"|'[^']*'|\S+)"
    ),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),  # JWT
    re.compile(r"\b[MN][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"),  # Discord 봇 토큰
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"[A-Za-z]+://[^\s:/@]+:[^\s@]+@"),  # 자격 증명이 든 URL
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
]


def redact(text: str) -> str:
    for pattern in _REDACT_PATTERNS:
        text = pattern.sub(lambda m: (m.group(1) + " [REDACTED]") if m.groups() else "[REDACTED]", text)
    return text


def load_config(path: Path = CONFIG_PATH) -> dict[str, dict]:
    """commands.json을 읽어 검증된 명령 표를 돌려준다. 형식이 틀리면 ValueError."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    commands = {}
    for name, spec in raw.get("commands", {}).items():
        if not _NAME.match(name):
            raise ValueError(f"명령 이름은 소문자 kebab-case여야 합니다: {name}")
        argv = spec.get("argv")
        if not (isinstance(argv, list) and argv and all(isinstance(a, str) and a for a in argv)):
            raise ValueError(f"{name}: argv는 비어 있지 않은 문자열 목록이어야 합니다.")
        cwd = spec.get("cwd")
        if cwd is not None and not Path(cwd).is_dir():
            raise ValueError(f"{name}: cwd 폴더가 없습니다: {cwd}")
        arg_pattern = spec.get("arg_pattern")
        if arg_pattern is True:
            arg_pattern = DEFAULT_ARG_PATTERN
        commands[name] = {
            "description": str(spec.get("description", ""))[:200],
            "argv": argv,
            "cwd": cwd,
            "needs_approval": spec.get("needs_approval", True) is not False,
            "timeout": min(int(spec.get("timeout", DEFAULT_TIMEOUT)), MAX_TIMEOUT),
            "arg_pattern": re.compile(arg_pattern) if arg_pattern else None,
        }
    if not commands:
        raise ValueError("허용 명령이 하나도 없습니다.")
    return commands


def advertise(commands: dict[str, dict]) -> list[dict]:
    return [
        {"name": n, "description": c["description"], "needs_approval": c["needs_approval"],
         "accepts_arg": c["arg_pattern"] is not None}
        for n, c in commands.items()
    ]


def _kill_tree(proc: subprocess.Popen) -> None:
    """시간 초과 시 자식·손자 프로세스까지 종료한다(파이프를 쥔 손자 때문에 멈추지 않게)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=15)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        proc.kill()


def _run_with_timeout(argv: list[str], cwd, timeout: int) -> tuple[int, str]:
    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(
        argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", shell=False, **flags,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
        return proc.returncode, output or ""
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            partial, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            partial = ""
        return -1, f"{timeout}초 시간 초과로 중단했습니다.\n{partial or ''}"


def execute(commands: dict[str, dict], name: str, arg: str = "") -> dict:
    """허용 목록 명령을 셸 없이 실행한다. 서버가 보낸 값은 이름 조회와 인자 검증에만 쓴다."""
    spec = commands.get(name)
    if spec is None:
        return {"exit_code": -1, "output": f"허용 목록에 없는 명령: {name}"}
    argv = list(spec["argv"])
    if arg:
        if spec["arg_pattern"] is None:
            return {"exit_code": -1, "output": f"{name}는 인자를 받지 않습니다."}
        if not spec["arg_pattern"].fullmatch(arg):
            return {"exit_code": -1, "output": "허용되지 않은 인자 형식입니다."}
        argv.append(arg)
    try:
        code, output = _run_with_timeout(argv, spec["cwd"], spec["timeout"])
    except OSError as e:
        output, code = f"실행 실패: {e}", -1
    output = redact(output)
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + f"\n...(출력 {len(output) - MAX_OUTPUT_CHARS}자 생략)"
    return {"exit_code": code, "output": output}


async def serve(url: str, credential: str, commands: dict[str, dict]) -> int | None:
    """허브에 접속해 실행 요청을 처리한다. 연결이 닫히면 close code를 돌려준다."""
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(url, heartbeat=30) as ws:
            await ws.send_json({"type": "hello", "token": credential, "commands": advertise(commands)})
            log.info("허브 연결: 명령 %d개 제공", len(commands))
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except json.JSONDecodeError:
                    log.warning("해석할 수 없는 메시지를 무시합니다.")
                    continue
                if not isinstance(data, dict) or data.get("type") != "run":
                    continue
                name, arg = str(data.get("command", "")), str(data.get("arg", "") or "")
                log.info("실행 요청: %r %r", name, arg)
                result = await asyncio.to_thread(execute, commands, name, arg)
                if ws.closed:  # 실행 중 서버가 연결을 닫았다(교체 등). 결과는 버린다.
                    break
                try:
                    await ws.send_json({"type": "result", "id": str(data.get("id", "")), **result})
                except aiohttp.ClientConnectionResetError:
                    break
            close_code = ws.close_code
            if close_code is None:  # 결과 전송 중 끊긴 경우, 남은 close 프레임에서 사유 코드를 읽는다
                try:
                    msg = await ws.receive(timeout=5)
                    if msg.type == aiohttp.WSMsgType.CLOSE:
                        close_code = msg.data
                except (asyncio.TimeoutError, aiohttp.ClientError):
                    pass
            log.warning("허브 연결 종료: code=%s", close_code)
            return close_code


async def main() -> None:
    credential = os.getenv("RUNNER_TOKEN", "")
    if len(credential) < 32:
        sys.exit("RUNNER_TOKEN 환경변수(32자 이상)를 설정하세요.")
    commands = load_config()
    url = os.environ.get("RUNNER_URL", DEFAULT_URL)
    delay = 2
    while True:
        started = asyncio.get_running_loop().time()
        try:
            code = await serve(url, credential, commands)
            if code in FATAL_CLOSE_CODES:
                sys.exit("토큰이 서버와 다릅니다." if code == 4401 else "다른 PC 실행기가 연결돼 이 실행기를 종료합니다.")
        except (aiohttp.ClientError, OSError) as e:
            log.warning("허브 접속 실패(%s). %d초 뒤 재시도 — SSH 터널이 열려 있는지 확인하세요.", e, delay)
        if asyncio.get_running_loop().time() - started > 60:
            delay = 2  # 한동안 정상 연결됐다면 재시도 간격을 처음부터
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
