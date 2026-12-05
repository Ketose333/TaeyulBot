"""PC 로컬 실행기(runner/pc_runner.py)와 연결하는 서버 쪽 허브.

- 웹소켓은 127.0.0.1에만 열린다. PC는 `ssh -L 8765:127.0.0.1:8765 <VM>` 터널로만 접속할 수 있어
  공용 포트를 새로 열지 않는다(SSH 키가 1차 인증).
- 첫 메시지 hello의 토큰을 RUNNER_TOKEN과 상수 시간 비교한다(2차 인증).
- 실행할 명령의 실제 argv는 PC 쪽 허용 목록에만 있고, 서버는 명령 이름과 검증된 인자 하나만 보낸다.
"""
import asyncio
import hmac
import json
import logging
import re
import uuid

from aiohttp import WSMsgType, web

log = logging.getLogger(__name__)

_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_COMMANDS = 50
MAX_DESCRIPTION = 200
HELLO_TIMEOUT = 10
MAX_MESSAGE_BYTES = 64 * 1024
# PC 실행기의 명령별 상한(pc_runner.MAX_TIMEOUT=180초)보다 약간 길게. 대기 중엔 해당 채널 대화가 줄을 선다.
RUN_TIMEOUT = 230  # 180 + taskkill 15 + 정리 5 + 여유


class RunnerUnavailable(RuntimeError):
    pass


class RunnerHub:
    def __init__(self, credential: str, host: str = "127.0.0.1", port: int = 8765):
        if not credential or len(credential) < 32:
            raise ValueError("RUNNER_TOKEN은 32자 이상이어야 합니다.")
        self._credential = credential
        self.host = host
        self.port = port
        self._ws: web.WebSocketResponse | None = None
        self._commands: dict[str, dict] = {}
        # job_id -> (요청을 보낸 연결, 결과 future). 연결이 끊기거나 교체되면 그 연결의 대기분만 실패 처리한다.
        self._pending: dict[str, tuple[web.WebSocketResponse, asyncio.Future]] = {}
        self._runner: web.AppRunner | None = None
        self._lock = asyncio.Lock()

    # --- 상태 ---------------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self._ws is not None and not self._ws.closed

    @property
    def commands(self) -> dict[str, dict]:
        return dict(self._commands) if self.connected else {}

    # --- 서버 수명 ------------------------------------------------------------
    async def start(self) -> int:
        app = web.Application(client_max_size=MAX_MESSAGE_BYTES)
        app.router.add_get("/runner", self._handle)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]  # port=0(테스트)일 때 실제 포트
        log.info("PC 실행기 허브 대기: ws://%s:%s/runner", self.host, self.port)
        return self.port

    async def stop(self) -> None:
        if self._ws is not None:
            await self._ws.close()
        if self._runner is not None:
            await self._runner.cleanup()

    # --- 연결 처리 -------------------------------------------------------------
    @staticmethod
    def _parse_commands(raw) -> dict[str, dict]:
        if not isinstance(raw, list) or len(raw) > MAX_COMMANDS:
            raise ValueError("commands 형식 오류")
        parsed = {}
        for c in raw:
            name = c.get("name") if isinstance(c, dict) else None
            if not isinstance(name, str) or not _NAME.match(name):
                raise ValueError(f"잘못된 명령 이름: {name!r}")
            parsed[name] = {
                "description": str(c.get("description", ""))[:MAX_DESCRIPTION],
                "needs_approval": c.get("needs_approval", True) is not False,
                "accepts_arg": bool(c.get("accepts_arg", False)),
            }
        return parsed

    async def _handle(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=MAX_MESSAGE_BYTES)
        await ws.prepare(request)
        try:
            hello = await asyncio.wait_for(ws.receive_json(), HELLO_TIMEOUT)
            if not isinstance(hello, dict):
                raise ValueError("hello는 JSON 객체여야 합니다.")
            presented = hello.get("token", "")
            if hello.get("type") != "hello" or not hmac.compare_digest(str(presented), self._credential):
                log.warning("PC 실행기 인증 실패")
                await ws.close(code=4401, message=b"unauthorized")
                return ws
            commands = self._parse_commands(hello.get("commands"))
        except (asyncio.TimeoutError, ValueError, TypeError, json.JSONDecodeError) as e:
            log.warning("PC 실행기 hello 처리 실패: %s", e)
            await ws.close(code=4400, message=b"bad hello")
            return ws

        async with self._lock:
            old = self._ws
            self._ws, self._commands = ws, commands
            if old is not None and not old.closed:
                self._fail_pending(old, "PC 실행기가 새 연결로 교체됐습니다.")
                await old.close(code=4409, message=b"replaced")
        await ws.send_json({"type": "welcome"})
        log.info("PC 실행기 연결: 명령 %d개", len(commands))

        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except json.JSONDecodeError:
                    continue
                if not isinstance(data, dict) or data.get("type") != "result":
                    continue
                owner_ws, fut = self._pending.get(str(data.get("id")), (None, None))
                if fut is not None and owner_ws is ws and not fut.done():
                    fut.set_result({
                        "exit_code": data.get("exit_code"),
                        "output": str(data.get("output", ""))[:4000],
                    })
        finally:
            self._fail_pending(ws, "PC 실행기 연결이 끊겼습니다.")
            if self._ws is ws:
                self._ws, self._commands = None, {}
            log.info("PC 실행기 연결 종료")
        return ws

    def _fail_pending(self, ws: web.WebSocketResponse, reason: str) -> None:
        for owner_ws, fut in list(self._pending.values()):
            if owner_ws is ws and not fut.done():
                fut.set_exception(RunnerUnavailable(reason))

    # --- 실행 요청 -------------------------------------------------------------
    async def run(self, name: str, arg: str = "", timeout: float = RUN_TIMEOUT) -> dict:
        if not self.connected:
            raise RunnerUnavailable("PC 실행기가 연결돼 있지 않습니다.")
        if name not in self._commands:
            raise RunnerUnavailable(f"허용 목록에 없는 명령입니다: {name}")
        job_id = uuid.uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        ws = self._ws
        self._pending[job_id] = (ws, fut)
        try:
            await ws.send_json({"type": "run", "id": job_id, "command": name, "arg": arg})
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            raise RunnerUnavailable(f"{int(timeout)}초 안에 결과가 오지 않았습니다.") from None
        finally:
            self._pending.pop(job_id, None)
