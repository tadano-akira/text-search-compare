from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config, db, indexer, search
from .embedder import Embedder


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db.init()
    app.state.embedder = await run_in_threadpool(Embedder)
    await run_in_threadpool(indexer.sync, app.state.embedder)
    yield


app = FastAPI(title="Text検索比較 API", lifespan=lifespan)
# Open WebUI は埋め込みを sandbox iframe で表示するため Origin が "null" になる
app.add_middleware(
    CORSMiddleware, allow_origins=["null"], allow_methods=["GET", "POST"], allow_headers=["*"]
)


@app.get("/api/status")
def status() -> dict:
    with db.connect() as con:
        documents = con.execute("SELECT count(*) FROM documents").fetchone()[0]
        chunks = con.execute("SELECT count(*) FROM chunks").fetchone()[0]
    return {"documents": documents, "chunks": chunks, "model": config.EMBED_MODEL}


@app.post("/api/reindex")
def reindex() -> dict:
    return indexer.sync(app.state.embedder)


@app.get("/api/search")
def run_search(
    q: Annotated[str, Query(min_length=1, max_length=2000)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    bm25_weight: Annotated[float, Query(gt=0, le=10)] = 1.0,
) -> dict:
    q = q.strip()
    if not q:
        raise HTTPException(422, "検索語が空です")
    query_vec = app.state.embedder.query(q)
    with db.connect() as con:
        return search.compare(con, q, query_vec, limit, bm25_weight)


@app.get("/api/documents/{document_id}")
def document(document_id: int) -> dict:
    with db.connect() as con:
        row = con.execute(
            "SELECT path, content FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(404, "文書が見つかりません")
    return dict(row)


app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
