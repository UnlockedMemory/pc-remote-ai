"""PC Remote + Antigravity AI Bridge Server for Windows."""

from __future__ import annotations

import asyncio
import json
import os
import platform
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from antigravity_bridge import AntigravityBridge
import win_control

PIN_CODE = os.environ.get("PC_REMOTE_PIN", "1234").strip()
PORT = int(os.environ.get("PC_REMOTE_PORT", "8765"))

app = FastAPI(title="PC Remote + Antigravity AI Server")


class ConnectionManager:
    def __init__(self) -> None:
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        raw = json.dumps(payload, ensure_ascii=False)
        for ws in list(self.active):
            try:
                await ws.send_text(raw)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.active.discard(ws)


manager = ConnectionManager()
bridge = AntigravityBridge(on_event=manager.broadcast)


def _check_pin(pin: str | None) -> None:
    if PIN_CODE and (pin or "").strip() != PIN_CODE:
        raise HTTPException(status_code=401, detail="Неверный PIN-код")


class PromptRequest(BaseModel):
    prompt: str
    model: str = "flash"


class NotifyRequest(BaseModel):
    text: str
    title: str = "Antigravity — работа завершена"
    status: str = "completed"  # completed | needs_reply | working | info
    needs_reply: bool = False
    options: list[str] = []


@app.get("/api/info")
async def get_info(x_pin: str | None = Header(default=None), pin: str | None = Query(default=None)) -> dict[str, Any]:
    _check_pin(x_pin or pin)
    return {
        "hostname": platform.node(),
        "ip": win_control.get_local_ip(),
        "mac": win_control.get_mac_address(),
        "port": PORT,
        "ai": bridge.status_info(),
    }


@app.get("/api/ai/messages")
async def get_ai_messages(
    x_pin: str | None = Header(default=None),
    pin: str | None = Query(default=None),
) -> dict[str, Any]:
    _check_pin(x_pin or pin)
    return {"messages": bridge.messages, "ai": bridge.status_info()}


@app.post("/api/ai/prompt")
async def send_ai_prompt(
    req: PromptRequest,
    x_pin: str | None = Header(default=None),
    pin: str | None = Query(default=None),
) -> dict[str, Any]:
    _check_pin(x_pin or pin)
    text = req.prompt.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Пустой запрос")
    msg = await bridge.submit_user_prompt(text, model=req.model)
    return {"ok": True, "message": msg}


@app.post("/api/ai/notify")
async def push_ai_notify(
    req: NotifyRequest,
    x_pin: str | None = Header(default=None),
    pin: str | None = Query(default=None),
) -> dict[str, Any]:
    """Endpoint for Antigravity to send questions or completion reports directly to the phone."""
    _check_pin(x_pin or pin)
    msg = await bridge.push_notification(
        text=req.text,
        title=req.title,
        status=req.status,
        needs_reply=req.needs_reply,
        options=req.options,
    )
    return {"ok": True, "delivered_clients": len(manager.active), "message": msg}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, pin: str | None = Query(default=None)) -> None:
    if PIN_CODE and (pin or "").strip() != PIN_CODE:
        await ws.close(code=4001, reason="Invalid PIN")
        return

    await manager.connect(ws)
    try:
        # Send initial handshake with PC info (including MAC for Wake-on-LAN) & chat history
        await ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "hostname": platform.node(),
                    "ip": win_control.get_local_ip(),
                    "mac": win_control.get_mac_address(),
                    "ai": bridge.status_info(),
                    "messages": bridge.messages,
                },
                ensure_ascii=False,
            )
        )

        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_type = data.get("type", "")

            if msg_type == "move":
                win_control.move_mouse(int(data.get("dx", 0)), int(data.get("dy", 0)))
            elif msg_type == "click":
                win_control.click_mouse(
                    button=str(data.get("button", "left")),
                    double=bool(data.get("double", False)),
                )
            elif msg_type == "scroll":
                win_control.scroll_mouse(dy=int(data.get("dy", 0)), dx=int(data.get("dx", 0)))
            elif msg_type == "key":
                win_control.trigger_key(str(data.get("key", "")))
            elif msg_type == "text":
                text = str(data.get("text", ""))
                if text:
                    win_control.type_text(text)
            elif msg_type == "power":
                action = str(data.get("action", ""))
                ok, info = win_control.power_action(action)
                await ws.send_text(json.dumps({"type": "toast", "ok": ok, "text": info}, ensure_ascii=False))
            elif msg_type == "ai_prompt":
                prompt = str(data.get("prompt", "")).strip()
                if prompt:
                    await bridge.submit_user_prompt(prompt, model=str(data.get("model", "flash")))
            elif msg_type == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:  # noqa: BLE001
        manager.disconnect(ws)


if __name__ == "__main__":
    import uvicorn

    ip = win_control.get_local_ip()
    mac = win_control.get_mac_address()
    print("=" * 56)
    print("  PC Remote + Antigravity AI Server")
    print(f"  IP:   {ip}:{PORT}")
    print(f"  MAC:  {mac}  (for Wake-on-LAN)")
    print(f"  PIN:  {PIN_CODE}")
    print(f"  AI:   {bridge.mode}")
    print("=" * 56)
    uvicorn.run(app, host="0.0.0.0", port=PORT)
