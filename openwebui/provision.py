"""Open WebUI に Pipe 関数を登録・更新する。compose 起動時に 1 回だけ動く。"""

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.environ["OPEN_WEBUI_URL"] + "/api/v1"
FUNCTION_ID = "text_search_compare"


def call(method: str, path: str, token: str | None = None, body: dict | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode()}") from e


# WEBUI_AUTH=False のときは空の資格情報で管理者トークンが得られる
token = call("POST", "/auths/signin", body={"email": "", "password": ""})["token"]
form = {
    "id": FUNCTION_ID,
    "name": "Text検索比較",
    "content": Path(__file__).with_name("text_search_compare.py").read_text(encoding="utf-8"),
    "meta": {"description": "ベクトル検索とベクトル+BM25検索の比較"},
}
exists = any(f["id"] == FUNCTION_ID for f in call("GET", "/functions/", token))
call("POST", f"/functions/id/{FUNCTION_ID}/update" if exists else "/functions/create", token, form)
if not call("GET", f"/functions/id/{FUNCTION_ID}", token)["is_active"]:
    call("POST", f"/functions/id/{FUNCTION_ID}/toggle", token)
if not exists:
    # 2 列比較が見やすいよう初回だけワイド表示にする。以後は利用者の設定を尊重する
    settings = call("GET", "/users/user/settings", token) or {}
    settings["ui"] = {**(settings.get("ui") or {}), "widescreenMode": True}
    call("POST", "/users/user/settings/update", token, settings)
print("更新しました" if exists else "登録しました")
