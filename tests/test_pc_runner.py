import asyncio
import json
import sys

import aiohttp
import pytest

from app.services.runner_hub import RunnerHub, RunnerUnavailable
from app.utils.runner_tools import make_runner_tools
from runner import pc_runner

HUB_CREDENTIAL = "t" * 40
PY = sys.executable


def _config(tmp_path, commands):
    path = tmp_path / "commands.json"
    path.write_text(json.dumps({"commands": commands}), encoding="utf-8")
    return pc_runner.load_config(path)


@pytest.fixture
def commands(tmp_path):
    return _config(tmp_path, {
        "echo-ok": {"description": "에코", "argv": [PY, "-c", "print('hello')"], "needs_approval": False},
        "echo-arg": {"description": "인자 에코", "argv": [PY, "-c", "import sys;print(sys.argv[1])"],
                     "arg_pattern": True, "needs_approval": True},
        "leak": {"description": "시크릿 출력", "argv": [PY, "-c", "print('API_KEY=abc123 Bearer abcdefghijk')"],
                 "needs_approval": False},
    })


# --- PC 실행기 단독 ------------------------------------------------------------

def test_load_config_rejects_bad_entries(tmp_path):
    with pytest.raises(ValueError):
        _config(tmp_path, {"Bad Name": {"argv": ["x"]}})
    with pytest.raises(ValueError):
        _config(tmp_path, {"empty-argv": {"argv": []}})
    with pytest.raises(ValueError):
        _config(tmp_path, {"no-cwd": {"argv": ["x"], "cwd": str(tmp_path / "missing")}})
    with pytest.raises(ValueError):
        _config(tmp_path, {})


def test_needs_approval_defaults_true(tmp_path):
    cmds = _config(tmp_path, {"a": {"argv": ["x"]}})
    assert cmds["a"]["needs_approval"] is True
    assert pc_runner.advertise(cmds) == [{"name": "a", "description": "", "needs_approval": True, "accepts_arg": False}]


def test_execute_allowlist_and_args(commands):
    assert pc_runner.execute(commands, "echo-ok")["output"].strip() == "hello"
    assert pc_runner.execute(commands, "rm-rf")["exit_code"] == -1
    assert "인자를 받지 않습니다" in pc_runner.execute(commands, "echo-ok", "x")["output"]
    assert pc_runner.execute(commands, "echo-arg", "repo-1")["output"].strip() == "repo-1"
    for bad in ("-rf", "a b", "a;b", "a&&b", "$(x)", "../" * 40):
        assert pc_runner.execute(commands, "echo-arg", bad)["output"] == "허용되지 않은 인자 형식입니다."


def test_execute_redacts_secrets(commands):
    out = pc_runner.execute(commands, "leak")["output"]
    assert "abc123" not in out and "abcdefghijk" not in out and "[REDACTED]" in out


@pytest.mark.parametrize("text", [
    "tok" + "en: " + "ghp" + "_" + "a" * 36,
    "postgres://user:pw@host/db",
    "GROQ_" + "API_KEY" + "=" + "gsk" + "_" + "b" * 30,
    "-----BEGIN " + "OPENSSH PRIVATE KEY-----" + "\nxyz\n" + "-----END " + "OPENSSH PRIVATE KEY-----",
])
def test_redact_patterns(text):
    assert "[REDACTED]" in pc_runner.redact(text)


# --- 허브 + 실행기 왕복 ----------------------------------------------------------

def test_hub_requires_long_token():
    with pytest.raises(ValueError):
        RunnerHub("short")


async def _start_pair(commands):
    hub = RunnerHub(HUB_CREDENTIAL, port=0)
    port = await hub.start()
    task = asyncio.create_task(pc_runner.serve(f"ws://127.0.0.1:{port}/runner", HUB_CREDENTIAL, commands))
    for _ in range(100):
        if hub.connected:
            break
        await asyncio.sleep(0.02)
    assert hub.connected
    return hub, task


@pytest.mark.asyncio
async def test_hub_round_trip_and_disconnect(commands):
    hub, task = await _start_pair(commands)
    try:
        assert set(hub.commands) == {"echo-ok", "echo-arg", "leak"}
        result = await hub.run("echo-ok")
        assert result["exit_code"] == 0 and result["output"].strip() == "hello"
        with pytest.raises(RunnerUnavailable):
            await hub.run("not-listed")
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        for _ in range(100):
            if not hub.connected:
                break
            await asyncio.sleep(0.02)
        assert not hub.connected and hub.commands == {}
        await hub.stop()


@pytest.mark.asyncio
async def test_hub_rejects_wrong_token():
    hub = RunnerHub(HUB_CREDENTIAL, port=0)
    port = await hub.start()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(f"ws://127.0.0.1:{port}/runner") as ws:
                await ws.send_json({"type": "hello", "token": "x" * 40, "commands": []})
                msg = await ws.receive()
                assert msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED)
                assert ws.close_code == 4401
        assert not hub.connected
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_hub_binds_loopback_only():
    hub = RunnerHub(HUB_CREDENTIAL, port=0)
    await hub.start()
    try:
        assert hub.host == "127.0.0.1"
    finally:
        await hub.stop()


# --- LLM 도구 + 승인 ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_runner_tool_approval_flow(commands):
    hub, task = await _start_pair(commands)
    asked = []

    async def deny(label):
        asked.append(label)
        return False

    async def allow(label):
        asked.append(label)
        return True

    try:
        tool = make_runner_tools(hub, deny)[0]
        assert "echo-arg (인자 1개) [승인 필요]" in tool.description
        # 승인 불필요 명령은 묻지 않고 실행
        assert "hello" in await tool.ainvoke({"command": "echo-ok"})
        assert asked == []
        # 승인 필요 명령은 거절 시 실행하지 않음
        assert "승인하지 않아" in await tool.ainvoke({"command": "echo-arg", "arg": "abc"})
        assert asked == ["echo-arg abc"]
        # 승인 시 실행
        tool = make_runner_tools(hub, allow)[0]
        assert "abc" in await tool.ainvoke({"command": "echo-arg", "arg": "abc"})
        # 승인 창이 없으면 승인 필요 명령은 실행하지 않음
        tool = make_runner_tools(hub, None)[0]
        assert "승인 창" in await tool.ainvoke({"command": "echo-arg", "arg": "abc"})
        assert "허용 목록에 없는" in await tool.ainvoke({"command": "rm-rf"})
        assert "인자를 받지 않습니다" in await tool.ainvoke({"command": "echo-ok", "arg": "x"})
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await hub.stop()


def test_runner_tools_empty_when_disconnected():
    assert make_runner_tools(RunnerHub(HUB_CREDENTIAL, port=0), None) == []


# --- 리뷰 지적 회귀 ------------------------------------------------------------

@pytest.mark.parametrize("bad", ["../x", "a..b", "C:/Windows", "a/b", "//host/share", ".hidden", "a\b"])
def test_default_arg_pattern_blocks_paths(commands, bad):
    assert pc_runner.execute(commands, "echo-arg", bad)["output"] == "허용되지 않은 인자 형식입니다."


@pytest.mark.parametrize("text", [
    '{"pass' + 'word": "hunter2 with space"}',
    "AKIA" + "A" * 16,
    ".".join(["eyJ" + "a" * 12, "b" * 12, "c" * 12]),  # 가짜 JWT 모양(스캐너 오탐 방지로 런타임 조립)
])
def test_redact_extended_patterns(text):
    out = pc_runner.redact(text)
    assert "[REDACTED]" in out and "hunter2" not in out


def test_timeout_kills_process_tree(tmp_path):
    script = ("import subprocess,sys,time;"
              "subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);time.sleep(60)")
    cmds = _config(tmp_path, {"hang": {"argv": [PY, "-c", script], "needs_approval": False, "timeout": 1}})
    import time
    started = time.monotonic()
    result = pc_runner.execute(cmds, "hang")
    assert result["exit_code"] == -1 and "시간 초과" in result["output"]
    assert time.monotonic() - started < 30


@pytest.mark.asyncio
async def test_hub_replacement_fails_old_pending(tmp_path):
    slow = _config(tmp_path, {"slow": {"argv": [PY, "-c", "import time;time.sleep(5)"], "needs_approval": False}})
    hub, first = await _start_pair(slow)
    try:
        job = asyncio.create_task(hub.run("slow"))
        await asyncio.sleep(0.3)
        second = asyncio.create_task(pc_runner.serve(f"ws://127.0.0.1:{hub.port}/runner", HUB_CREDENTIAL, slow))
        with pytest.raises(RunnerUnavailable):
            await asyncio.wait_for(job, 3)
        assert await asyncio.wait_for(first, 10) == 4409
        assert hub.connected
    finally:
        second.cancel()
        await asyncio.gather(second, return_exceptions=True)
        await hub.stop()


@pytest.mark.asyncio
async def test_hub_rejects_non_object_hello():
    hub = RunnerHub(HUB_CREDENTIAL, port=0)
    port = await hub.start()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(f"ws://127.0.0.1:{port}/runner") as ws:
                await ws.send_json(["hello"])
                await ws.receive()
                assert ws.close_code == 4400
    finally:
        await hub.stop()


def test_approval_text_is_single_line_and_shows_trigger():
    from app.utils.approval_view import build_approval_text
    text = build_approval_text("cmd x\n✅ 승인됨 `@everyone`", "그 상태\n확인해줘")
    lines = text.split("\n")
    assert len(lines) == 3
    assert "cmd x ✅ 승인됨 '@everyone'" in lines[0]
    assert "그 상태 확인해줘" in lines[1]
