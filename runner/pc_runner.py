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
import subprocess
import sys
from pathlib import Path

import aiohttp

log = logging.getLogger("pc_runner")

CONFIG_PATH = Path(__file__).with_name("commands.json")
DEFAULT_URL = "ws://127.0.0.1:8765/runner"
MAX_OUTPUT_CHARS = 3500
DEFAULT_TIMEOUT = 120
_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"[A-Za-z]+://[^\s:/@]+:[^\s@]+@"),  # 자격 증명이 든 URL
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
]


def redact(text: str) -> str:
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


    except subprocess.TimeoutExpired:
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
    except OSError as e:
        output, code = f"실행 실패: {e}", -1
    output = redact(output)
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + f"\n...(출력 {len(output) - MAX_OUTPUT_CHARS}자 생략)"
    return {"exit_code": code, "output": output}


    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(url, heartbeat=30) as ws:
            log.info("허브 연결: 명령 %d개 제공", len(commands))
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                    continue
                name, arg = str(data.get("command", "")), str(data.get("arg", "") or "")
                result = await asyncio.to_thread(execute, commands, name, arg)


async def main() -> None:
        sys.exit("RUNNER_TOKEN 환경변수(32자 이상)를 설정하세요.")
    commands = load_config()
    url = os.environ.get("RUNNER_URL", DEFAULT_URL)
    delay = 2
    while True:
        try:
        except (aiohttp.ClientError, OSError) as e:
            log.warning("허브 접속 실패(%s). %d초 뒤 재시도 — SSH 터널이 열려 있는지 확인하세요.", e, delay)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
