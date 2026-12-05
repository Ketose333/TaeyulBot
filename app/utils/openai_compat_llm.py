"""추가 의존성 없이 httpx로 OpenAI 호환 채팅 API(Cerebras·Mistral·OpenRouter·GitHub Models)를 호출한다."""
from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool

from app.utils.error_dm import redact_error_text


def _to_openai_messages(messages: list[BaseMessage]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for msg in messages:
        if isinstance(msg, SystemMessage):
            converted.append({"role": "system", "content": str(msg.content)})
        elif isinstance(msg, HumanMessage):
            converted.append({"role": "user", "content": str(msg.content)})
        elif isinstance(msg, ToolMessage):
            converted.append({
                "role": "tool",
                "tool_call_id": msg.tool_call_id,
                "content": str(msg.content),
            })
        elif isinstance(msg, AIMessage):
            item: dict[str, Any] = {"role": "assistant", "content": str(msg.content or "")}
            if getattr(msg, "tool_calls", None):
                item["tool_calls"] = [
                    {
                        "id": tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc.get("args") or {}, ensure_ascii=False),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            converted.append(item)
        else:
            converted.append({"role": "user", "content": str(msg.content)})
    return converted


def _parse_tool_calls(raw_calls: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    parsed: list[dict[str, Any]] = []
    for tc in raw_calls or []:
        fn = tc.get("function") or {}
        raw_args = fn.get("arguments")
        if isinstance(raw_args, dict):
            args = raw_args
        elif isinstance(raw_args, str) and raw_args.strip():
            try:
                loaded = json.loads(raw_args)
                args = loaded if isinstance(loaded, dict) else {}
            except json.JSONDecodeError:
                args = {}
        else:
            args = {}
        parsed.append({
            "id": tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
            "name": fn.get("name", ""),
            "args": args,
        })
    return parsed


class OpenAICompatChatClient:
    """LangChain ainvoke / bind_tools 인터페이스와 호환되는 경량 OpenAI 호환 클라이언트."""

    def __init__(
        self,
        *,
        provider: str,
        model: str,
        api_key: str,
        base_url: str,
        temperature: float = 0.7,
        timeout: float = 30.0,
        tools: list[dict[str, Any]] | None = None,
    ):
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.timeout = timeout
        self._tools = list(tools or [])

    def bind_tools(self, tools: list[Any]) -> "OpenAICompatChatClient":
        schemas = [convert_to_openai_tool(t) for t in tools]
        return OpenAICompatChatClient(
            provider=self.provider,
            model=self.model,
            api_key=self.api_key,
            base_url=self.base_url,
            temperature=self.temperature,
            timeout=self.timeout,
            tools=schemas,
        )

    async def ainvoke(self, messages: list[BaseMessage], stop: list[str] | None = None) -> AIMessage:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": _to_openai_messages(messages),
            "temperature": self.temperature,
        }
        if stop:
            payload["stop"] = stop[:4]
        if self._tools:
            payload["tools"] = self._tools
            payload["tool_choice"] = "auto"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)

        if resp.status_code >= 400:
            raw_detail = ""
            try:
                err_json = resp.json()
                if isinstance(err_json, dict):
                    err_obj = err_json.get("error")
                    if isinstance(err_obj, dict) and err_obj.get("message"):
                        raw_detail = str(err_obj["message"])
                    elif err_json.get("message"):
                        raw_detail = str(err_json["message"])
            except Exception:
                raw_detail = ""
            if not raw_detail:
                raw_detail = resp.text or getattr(resp, "reason_phrase", "") or ""
            if self.api_key and len(self.api_key) >= 8:
                raw_detail = raw_detail.replace(self.api_key, "[REDACTED]")
            sanitized = " ".join(redact_error_text(raw_detail).split())[:240]
            raise RuntimeError(f"HTTP {resp.status_code}: {sanitized}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return AIMessage(content="")
        msg = choices[0].get("message") or {}
        content = msg.get("content") or ""
        tool_calls = _parse_tool_calls(msg.get("tool_calls"))
        return AIMessage(content=content, tool_calls=tool_calls)
