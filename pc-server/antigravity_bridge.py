"""Bridge between PC Remote server and local Antigravity ConversationService (with optional Gemini fallback)."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import time
import uuid
from typing import Any, Callable, Awaitable

import httpx


class AntigravityBridge:
    def __init__(
        self,
        on_event: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        self.on_event = on_event
        self.ls_address = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
        self.csrf_token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
        self.project_id = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.brain_dir = Path.home() / ".gemini" / "antigravity" / "brain"

        self.messages: list[dict[str, Any]] = []
        self._active_tasks: set[asyncio.Task[Any]] = set()

    @property
    def mode(self) -> str:
        if self.ls_address and self.csrf_token:
            return "antigravity"
        if self.gemini_api_key:
            return "gemini_api"
        return "webhook_only"

    def status_info(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "connected": self.mode in ("antigravity", "gemini_api"),
            "antigravity_configured": bool(self.ls_address and self.csrf_token),
        }

    async def add_and_broadcast(self, msg: dict[str, Any]) -> dict[str, Any]:
        msg.setdefault("id", str(uuid.uuid4()))
        msg.setdefault("timestamp", int(time.time() * 1000))
        self.messages.append(msg)
        # Keep last 100 messages in memory
        if len(self.messages) > 100:
            self.messages = self.messages[-100:]
        await self.on_event({"type": "ai_message", "message": msg})
        return msg

    async def push_notification(
        self,
        text: str,
        title: str = "Antigravity",
        status: str = "completed",
        needs_reply: bool = False,
        options: list[str] | None = None,
    ) -> dict[str, Any]:
        """Allows Antigravity (or local scripts) to push completion notices or questions to the Android app."""
        msg = {
            "role": "assistant",
            "title": title,
            "text": text,
            "status": status,  # "completed" | "needs_reply" | "working" | "info"
            "needs_reply": needs_reply,
            "options": options or [],
        }
        return await self.add_and_broadcast(msg)

    async def submit_user_prompt(self, prompt_text: str, model: str = "flash") -> dict[str, Any]:
        user_msg = await self.add_and_broadcast(
            {
                "role": "user",
                "title": "Вы",
                "text": prompt_text,
                "status": "sent",
                "needs_reply": False,
                "options": [],
            }
        )
        task = asyncio.create_task(self._process_prompt(prompt_text, model))
        self._active_tasks.add(task)
        task.add_done_callback(self._active_tasks.discard)
        return user_msg

    async def _process_prompt(self, prompt_text: str, model: str) -> None:
        await self.on_event({"type": "ai_status", "status": "working", "text": "Antigravity думает..."})
        try:
            if self.mode == "antigravity":
                reply_text = await self._ask_antigravity(prompt_text, model=model)
                await self.push_notification(
                    text=reply_text,
                    title="Antigravity — работа завершена",
                    status="completed",
                    needs_reply=False,
                )
            elif self.mode == "gemini_api":
                reply_text = await self._ask_gemini_api(prompt_text)
                await self.push_notification(
                    text=reply_text,
                    title="Gemini AI — работа завершена",
                    status="completed",
                    needs_reply=False,
                )
            else:
                await self.push_notification(
                    text=(
                        "Сервер запущен без переменных Antigravity (ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN) "
                        "и без GEMINI_API_KEY.\n\n"
                        "Запустите сервер через Antigravity (тогда все запросы пойдут напрямую в Antigravity) "
                        "или задайте переменную окружения GEMINI_API_KEY."
                    ),
                    title="Antigravity не подключён",
                    status="info",
                    needs_reply=False,
                )
        except Exception as exc:  # noqa: BLE001
            await self.push_notification(
                text=f"Ошибка при обращении к ИИ: {exc}",
                title="Ошибка ИИ",
                status="error",
                needs_reply=False,
            )
        finally:
            await self.on_event({"type": "ai_status", "status": "idle", "text": "Готов"})

    async def _ask_antigravity(self, prompt_text: str, model: str = "flash") -> str:
        base_url = f"http://{self.ls_address}/product.v1.ConversationService"
        headers = {
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": self.csrf_token,
        }
        payload: dict[str, Any] = {
            "title": f"Mobile: {prompt_text[:40]}",
            "model": model,
            "tags": ["pc-remote-mobile"],
            "prompt": [{"text": prompt_text}],
        }
        if self.project_id:
            payload["projectId"] = self.project_id

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{base_url}/CreateConversation", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            conv = data.get("conversation", data)
            conv_id = conv.get("id")
            if not conv_id:
                raise RuntimeError(f"Не удалось получить ID диалога: {data}")

            # Poll GetConversation until idle (max 3 minutes)
            deadline = time.monotonic() + 180.0
            summary = ""
            while time.monotonic() < deadline:
                await asyncio.sleep(1.5)
                get_resp = await client.post(
                    f"{base_url}/GetConversation",
                    headers=headers,
                    json={"conversationId": conv_id},
                )
                if get_resp.status_code != 200:
                    continue
                state = get_resp.json().get("state", {})
                run_state = state.get("runState", "")
                summary = state.get("summary", summary)
                if run_state == "RUN_STATE_IDLE":
                    break

            transcript_reply = self._read_last_assistant_reply(conv_id)
            if transcript_reply:
                return transcript_reply
            return summary or "Задача выполнена в Antigravity (подробности в диалоге на ПК)."

    def _read_last_assistant_reply(self, conv_id: str) -> str | None:
        transcript = self.brain_dir / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            return None
        last_text: str | None = None
        try:
            for line in transcript.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                role = str(entry.get("role", "")).lower()
                if role in ("assistant", "model"):
                    text = entry.get("text") or entry.get("content")
                    if isinstance(text, str) and text.strip():
                        last_text = text.strip()
                    elif isinstance(text, list):
                        parts = [
                            p.get("text", "")
                            for p in text
                            if isinstance(p, dict) and isinstance(p.get("text"), str)
                        ]
                        joined = "\n".join(p for p in parts if p.strip()).strip()
                        if joined:
                            last_text = joined
        except OSError:
            return None
        return last_text

    async def _ask_gemini_api(self, prompt_text: str) -> str:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        body = {"contents": [{"parts": [{"text": prompt_text}]}]}
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                return "Пустой ответ от Gemini API."
            parts = candidates[0].get("content", {}).get("parts", [])
            return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
