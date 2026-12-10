"""Groq LPU API client with autonomous tool-calling loop and structured JSON extraction."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from groq import AsyncGroq, AuthenticationError, BadRequestError, NotFoundError

ToolHandler = Callable[[dict[str, Any]], Awaitable[str]]


@dataclass
class AgentTool:
    """Tool schema + async executor exposed to Groq function calling."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler

    def to_groq_spec(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract a JSON object from raw model output, handling markdown fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object from LLM response.")
    return data


class GroqAgentClient:
    """Async Groq client supporting multi-step tool-calling and JSON synthesis."""

    def __init__(self, api_key: str | None, model: str = "openai/gpt-oss-20b") -> None:
        self.model = model
        self._enabled = bool(api_key and api_key.strip())
        self._client = AsyncGroq(api_key=api_key.strip()) if self._enabled and api_key else None

    @property
    def is_enabled(self) -> bool:
        return self._enabled and self._client is not None

    async def _create_completion(self, **kwargs: Any) -> Any:
        assert self._client is not None
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                return await self._client.chat.completions.create(**kwargs)
            except (AuthenticationError, BadRequestError, NotFoundError) as exc:
                raise RuntimeError(f"Groq API rejected request: {exc}") from exc
            except Exception as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"Groq API call failed after retries: {last_exc}") from last_exc

    async def run_tool_loop(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[AgentTool],
        max_steps: int = 5,
        temperature: float = 0.2,
    ) -> tuple[dict[str, Any], list[str]]:
        """Execute an autonomous Groq tool-calling loop until JSON output is returned."""
        if not self.is_enabled:
            raise RuntimeError("GroqAgentClient called without GROQ_API_KEY configured.")

        tool_map = {t.name: t for t in tools}
        tool_specs = [t.to_groq_spec() for t in tools]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        tools_called: list[str] = []

        for step in range(max_steps):
            use_tools = bool(tool_specs) and step < max_steps - 1
            kwargs: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_completion_tokens": 2200,
            }
            if self.model.startswith("openai/gpt-oss"):
                kwargs["reasoning_effort"] = "low"
            if use_tools:
                kwargs["tools"] = tool_specs
                kwargs["tool_choice"] = "auto"
            else:
                kwargs["response_format"] = {"type": "json_object"}

            response = await self._create_completion(**kwargs)
            msg = response.choices[0].message

            if msg.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments or "{}",
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )
                for tc in msg.tool_calls:
                    name = tc.function.name
                    tools_called.append(name)
                    tool = tool_map.get(name)
                    if tool is None:
                        result_str = json.dumps({"error": f"Unknown tool: {name}"})
                    else:
                        try:
                            args = json.loads(tc.function.arguments or "{}")
                            if not isinstance(args, dict):
                                args = {}
                        except json.JSONDecodeError:
                            args = {}
                        try:
                            result_str = await tool.handler(args)
                        except Exception as exc:
                            result_str = json.dumps({"error": str(exc)})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result_str,
                        }
                    )
                continue

            content = msg.content or "{}"
            try:
                parsed = extract_json_object(content)
                return parsed, tools_called
            except Exception:
                messages.append({"role": "assistant", "content": content})
                messages.append(
                    {
                        "role": "user",
                        "content": "Return ONLY a valid JSON object matching the requested schema.",
                    }
                )

        raise RuntimeError("Agent exhausted max_steps without returning valid JSON.")

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2400,
    ) -> dict[str, Any]:
        """Single-turn structured JSON synthesis via Groq."""
        if not self.is_enabled:
            raise RuntimeError("GroqAgentClient called without GROQ_API_KEY configured.")

        req_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        if self.model.startswith("openai/gpt-oss"):
            req_kwargs["reasoning_effort"] = "low"
        response = await self._create_completion(**req_kwargs)
        content = response.choices[0].message.content or "{}"
        return extract_json_object(content)
