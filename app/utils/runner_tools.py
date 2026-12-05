"""PC 실행기 명령을 LLM 도구로 노출한다(오너 세션 + 실행기 연결 시에만).

needs_approval 명령은 approver(디스코드 승인 버튼)가 True를 돌려줄 때만 실행한다.
"""
from typing import Awaitable, Callable

from langchain_core.tools import tool

from app.services.runner_hub import RunnerHub, RunnerUnavailable

Approver = Callable[[str], Awaitable[bool]]
MAX_ARG_CHARS = 200


def make_runner_tools(hub: RunnerHub, approver: Approver | None) -> list:
    commands = hub.commands
    if not commands:
        return []
    catalog = "\n".join(
        f"- {name}{' (인자 1개)' if c['accepts_arg'] else ''}{' [승인 필요]' if c['needs_approval'] else ''}: {c['description']}"
        for name, c in commands.items()
    )

    async def run_pc_command(command: str, arg: str = "") -> str:
        spec = hub.commands.get(command)
        if spec is None:
            return f"허용 목록에 없는 명령입니다: {command}"
        arg = (arg or "").strip()
        if arg and not spec["accepts_arg"]:
            return f"{command}는 인자를 받지 않습니다."
        if len(arg) > MAX_ARG_CHARS:
            return f"인자는 {MAX_ARG_CHARS}자 이하여야 합니다."
        if spec["needs_approval"]:
            if approver is None:
                return "승인 창을 띄울 수 없는 대화라 실행하지 않았습니다."
            label = f"{command} {arg}".strip()
            if not await approver(label):
                return f"오너가 승인하지 않아 실행하지 않았습니다: {label}"
        try:
            result = await hub.run(command, arg)
        except RunnerUnavailable as e:
            return str(e)
        return f"exit_code={result['exit_code']}\n{result['output']}"

    run_pc_command.__doc__ = (
        "오너 PC의 로컬 실행기에서 허용 목록 명령을 실행하고 결과를 받는다. "
        "임의 셸 명령은 실행할 수 없고 아래 이름만 쓸 수 있다.\n" + catalog
    )
    return [tool(run_pc_command)]
