import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

import sqlite_vec

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
    id      INTEGER PRIMARY KEY,
    path    TEXT NOT NULL UNIQUE,   -- doc/ からの相対パス
    sha256  TEXT NOT NULL,
    content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    seq         INTEGER NOT NULL,
    text        TEXT NOT NULL,
    embedding   BLOB NOT NULL       -- float32 の正規化済みベクトル
);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
-- 形態素解析済みの語を空白区切りで入れる。rowid = chunks.id
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
    USING fts5(tokens, tokenize = "unicode61 remove_diacritics 0");
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """1 リクエスト 1 接続。正常終了で commit、例外で rollback。"""
    con = sqlite3.connect(config.DB_PATH, timeout=30)
    try:
        con.row_factory = sqlite3.Row
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        with con:
            yield con
    finally:
        con.close()


def init() -> None:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(SCHEMA)
