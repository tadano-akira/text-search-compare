"""doc/ の内容を SQLite に同期する。変更のあったファイルだけ処理する。"""

import hashlib
import json
import logging
import sqlite3
import threading

from . import config, db, text
from .embedder import Embedder

log = logging.getLogger("uvicorn.error")
_TOKENIZER_VERSION = 2  # text.tokenize の規則を変えたら上げる
_lock = threading.Lock()


def _fingerprint() -> str:
    """これが変わったら既存の索引は使えないので全件作り直す。"""
    return json.dumps(
        [config.EMBED_MODEL, config.DOC_PREFIX, config.CHUNK_CHARS, config.CHUNK_OVERLAP,
         _TOKENIZER_VERSION]
    )


def _delete(con: sqlite3.Connection, document_id: int) -> None:
    con.execute(
        "DELETE FROM chunks_fts WHERE rowid IN (SELECT id FROM chunks WHERE document_id = ?)",
        (document_id,),
    )
    con.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
    con.execute("DELETE FROM documents WHERE id = ?", (document_id,))


def sync(embedder: Embedder) -> dict:
    result: dict = {"added": 0, "updated": 0, "deleted": 0, "unchanged": 0, "errors": []}
    with _lock:
        with db.connect() as con:
            saved = con.execute("SELECT value FROM meta WHERE key = 'fingerprint'").fetchone()
            if saved is None or saved["value"] != _fingerprint():
                for table in ("chunks_fts", "chunks", "documents"):
                    con.execute(f"DELETE FROM {table}")
                con.execute(
                    "INSERT OR REPLACE INTO meta VALUES ('fingerprint', ?)", (_fingerprint(),)
                )
            known = {
                r["path"]: (r["id"], r["sha256"])
                for r in con.execute("SELECT id, path, sha256 FROM documents")
            }

        seen = set()
        for file in sorted(config.DOC_DIR.rglob("*")):
            if not file.is_file() or file.suffix.lower() not in config.EXTENSIONS:
                continue
            path = file.relative_to(config.DOC_DIR).as_posix()
            seen.add(path)
            try:
                raw = file.read_bytes()
                sha = hashlib.sha256(raw).hexdigest()
                old = known.get(path)
                if old and old[1] == sha:
                    result["unchanged"] += 1
                    continue
                content = text.decode(raw)
                chunks = text.chunk(content, config.CHUNK_CHARS, config.CHUNK_OVERLAP)
                # ファイル名も検索対象にするため、両方式とも先頭にタイトルとして付ける
                titled = [f"{file.stem}\n{c}" for c in chunks]
                vectors = embedder.documents(titled) if titled else []
                tokens = [" ".join(t for t, _, _ in text.tokenize(c)) for c in titled]
                with db.connect() as con:
                    if old:
                        _delete(con, old[0])
                    doc_id = con.execute(
                        "INSERT INTO documents (path, sha256, content) VALUES (?, ?, ?)",
                        (path, sha, content),
                    ).lastrowid
                    for seq, (body, vec, tok) in enumerate(zip(chunks, vectors, tokens)):
                        chunk_id = con.execute(
                            "INSERT INTO chunks (document_id, seq, text, embedding)"
                            " VALUES (?, ?, ?, ?)",
                            (doc_id, seq, body, vec),
                        ).lastrowid
                        con.execute(
                            "INSERT INTO chunks_fts (rowid, tokens) VALUES (?, ?)", (chunk_id, tok)
                        )
                result["updated" if old else "added"] += 1
            except (OSError, ValueError) as e:
                log.warning("取り込み失敗 %s: %s", path, e)
                result["errors"].append({"path": path, "message": str(e)})

        with db.connect() as con:
            for path, (doc_id, _) in known.items():
                if path not in seen:
                    _delete(con, doc_id)
                    result["deleted"] += 1
    log.info("索引同期: %s", result)
    return result
