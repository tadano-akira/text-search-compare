"""
title: Text検索比較
description: doc/ のテキストを、ベクトル検索とベクトル+BM25検索で比較表示する
version: 1.0.0
"""

from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, Field


class Pipe:
    class Valves(BaseModel):
        INTERNAL_URL: str = Field("http://search-api:8000", description="コンテナ間通信用のURL")
        PUBLIC_URL: str = Field("http://localhost:8300", description="ブラウザから見えるURL")

    def __init__(self):
        self.valves = self.Valves()

    async def pipe(self, body: dict, __event_emitter__=None, __task__=None) -> str:
        if __task__:  # タイトル生成などの裏タスクでは検索しない
            return ""
        query = self._last_user_text(body.get("messages", []))
        if not query:
            return "検索したい内容を入力してください。"
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                res = await client.get(f"{self.valves.INTERNAL_URL}/api/status")
                res.raise_for_status()
                status = res.json()
        except httpx.HTTPError as e:
            return f"検索APIに接続できません（{type(e).__name__}）。`docker compose ps` で search-api の状態を確認してください。"

        url = f"{self.valves.PUBLIC_URL}/?{urlencode({'q': query})}"
        await __event_emitter__({"type": "embeds", "data": {"embeds": [url]}})
        return f"「{query}」を {status['documents']} 文書から検索しました。"

    @staticmethod
    def _last_user_text(messages: list[dict]) -> str:
        for message in reversed(messages):
            if message.get("role") == "user":
                content = message.get("content") or ""
                if isinstance(content, list):
                    content = " ".join(p.get("text", "") for p in content if p.get("type") == "text")
                return content.strip()
        return ""
