from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any

from core import parse_task


SYSTEM_PROMPT = """你是校园效率规划助手。请把用户的中文任务解析为 JSON。
只返回 JSON，字段为 title、deadline（ISO 8601）、duration_minutes、priority（高/中/低）、
category（学习/事务/生活/其他）、next_action。不能虚构不存在的日期。"""
DEFAULT_API_BASE = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"


def get_llm_config(
    api_key: str | None = None,
    api_base: str | None = None,
    model: str | None = None,
) -> dict[str, str]:
    resolved_key = (
        api_key
        or os.getenv("AI_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("DEEPSEEK_API_KEY")
        or ""
    ).strip()
    resolved_base = (api_base or os.getenv("AI_API_BASE") or DEFAULT_API_BASE).strip().rstrip("/")
    resolved_model = (model or os.getenv("AI_MODEL") or DEFAULT_MODEL).strip()
    return {"api_key": resolved_key, "api_base": resolved_base, "model": resolved_model}


def has_llm_config(api_key: str | None = None) -> bool:
    return bool(get_llm_config(api_key=api_key)["api_key"])


def _chat_endpoint(api_base: str) -> str:
    base = api_base.strip().rstrip("/")
    return base if base.endswith("/chat/completions") else f"{base}/chat/completions"


def _post_chat(config: dict[str, str], payload: dict[str, Any], timeout: int = 20) -> dict[str, Any]:
    if not config["api_key"]:
        raise ValueError("请先填写 API 密钥")
    request = urllib.request.Request(
        _chat_endpoint(config["api_base"]),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {config['api_key']}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            raw = exc.read().decode("utf-8", errors="replace")
            detail = str(json.loads(raw).get("error", {}).get("message", ""))[:140]
        except (ValueError, AttributeError):
            detail = ""
        suffix = f"：{detail}" if detail else ""
        raise RuntimeError(f"API 请求失败（HTTP {exc.code}）{suffix}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"无法连接 API：{exc.reason}") from exc
    except TimeoutError as exc:
        raise RuntimeError("API 请求超时") from exc


def _message_text(result: dict[str, Any]) -> str:
    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("API 返回中没有可用的消息内容") from exc
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return str(content).strip()


def test_llm_connection(
    api_key: str | None = None,
    api_base: str | None = None,
    model: str | None = None,
) -> tuple[bool, str]:
    config = get_llm_config(api_key=api_key, api_base=api_base, model=model)
    if not config["api_key"]:
        return False, "请先填写 API 密钥"
    payload = {
        "model": config["model"],
        "temperature": 0,
        "max_tokens": 32,
        "messages": [{"role": "user", "content": "只回复：连接成功"}],
    }
    try:
        result = _post_chat(config, payload)
        reply = _message_text(result)[:40] or "已收到响应"
        return True, f"连接成功 · {config['model']} · {reply}"
    except (RuntimeError, ValueError) as exc:
        return False, str(exc)


def parse_task_with_llm(
    text: str,
    now: datetime | None = None,
    api_key: str | None = None,
    api_base: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Use an OpenAI-compatible endpoint, falling back to the local parser."""
    local = parse_task(text, now=now)
    config = get_llm_config(api_key=api_key, api_base=api_base, model=model)
    if not config["api_key"]:
        local["ai_mode"] = "本地智能解析 · 未配置 API"
        return local

    payload = {
        "model": config["model"],
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"当前时间：{(now or datetime.now()).isoformat(timespec='minutes')}\n任务：{text}",
            },
        ],
    }

    try:
        result = _post_chat(config, payload, timeout=20)
        content = _message_text(result)
        if content.startswith("```"):
            content = content.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        enhanced = json.loads(content)
        deadline = datetime.fromisoformat(str(enhanced["deadline"]).replace("Z", "+00:00"))
        priority = str(enhanced.get("priority", local["priority"]))
        if priority not in {"高", "中", "低"}:
            priority = local["priority"]
        category = str(enhanced.get("category", local["category"]))
        if category not in {"学习", "事务", "生活", "其他"}:
            category = local["category"]
        merged = {
            **local,
            "title": str(enhanced.get("title", local["title"]))[:42],
            "deadline": deadline,
            "deadline_text": deadline.strftime("%m月%d日 %H:%M"),
            "duration_minutes": int(enhanced.get("duration_minutes", local["duration_minutes"])),
            "priority": priority,
            "category": category,
            "next_action": enhanced.get("next_action", local["next_action"]),
            "ai_mode": f"API 增强 · {config['model']}",
        }
        merged["schedule_blocks"] = local["schedule_blocks"]
        return merged
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, RuntimeError) as exc:
        local["ai_mode"] = "API 调用失败 · 已回退本地解析"
        local["ai_error"] = str(exc)[:180]
        return local

