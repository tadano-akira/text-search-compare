"""ベクトル検索と、ベクトル + BM25 のハイブリッド検索。"""

import sqlite3

from . import config, text


def _rank(rows: list[sqlite3.Row]) -> dict[int, tuple[int, float]]:
    """スコア順の行を {chunk_id: (順位, スコア)} にする。"""
    return {r["id"]: (i, r["score"]) for i, r in enumerate(rows, start=1)}


def vector_ranking(con: sqlite3.Connection, query_vec: bytes) -> dict[int, tuple[int, float]]:
    # 検証用の規模なので近似索引は使わず全件を厳密に比較する
    return _rank(
        con.execute(
            "SELECT id, 1 - vec_distance_cosine(embedding, ?) AS score"
            " FROM chunks ORDER BY score DESC, id",
            (query_vec,),
        ).fetchall()
    )


def bm25_ranking(con: sqlite3.Connection, terms: list[str]) -> dict[int, tuple[int, float]]:
    if not terms:
        return {}
    match = " OR ".join('"' + t.replace('"', '""') + '"' for t in terms)
    # FTS5 の bm25() は「小さいほど良い」負値なので符号を反転する
    return _rank(
        con.execute(
            "SELECT rowid AS id, -bm25(chunks_fts) AS score"
            " FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY score DESC, rowid",
            (match,),
        ).fetchall()
    )


def rrf(*rankings: tuple[dict[int, tuple[int, float]], float]) -> dict[int, float]:
    """Reciprocal Rank Fusion。尺度の違うスコアを順位だけで統合する。引数は (順位表, 重み)。"""
    fused: dict[int, float] = {}
    for ranking, weight in rankings:
        for chunk_id, (rank, _) in ranking.items():
            fused[chunk_id] = fused.get(chunk_id, 0.0) + weight / (config.RRF_K + rank)
    return fused


def _highlights(body: str, terms: set[str]) -> list[list[int]]:
    return [[start, end] for term, start, end in text.tokenize(body) if term in terms]


def compare(
    con: sqlite3.Connection, query: str, query_vec: bytes, limit: int, bm25_weight: float
) -> dict:
    terms = list(dict.fromkeys(t for t, _, _ in text.tokenize(query)))
    vector = vector_ranking(con, query_vec)
    bm25 = bm25_ranking(con, terms)
    chunks = {
        r["id"]: r
        for r in con.execute(
            "SELECT c.id, c.document_id, c.text, d.path"
            " FROM chunks c JOIN documents d ON d.id = c.document_id"
        )
    }

    def to_files(scores: dict[int, float]) -> list[dict]:
        """チャンク順位をファイル順位にする。ファイルの代表は最上位のチャンク。"""
        results: list[dict] = []
        seen: set[int] = set()
        # RRF は「1位+2位」と「2位+1位」が同点になる。同点なら語が一致した方を上にする
        def order(i: int) -> tuple[float, float, int]:
            return -scores[i], bm25[i][0] if i in bm25 else float("inf"), vector[i][0]

        for chunk_id in sorted(scores, key=order):
            row = chunks[chunk_id]
            if row["document_id"] in seen:
                continue
            seen.add(row["document_id"])
            bm = bm25.get(chunk_id)
            results.append(
                {
                    "rank": len(results) + 1,
                    "document_id": row["document_id"],
                    "path": row["path"],
                    "text": row["text"],
                    "highlights": _highlights(row["text"], set(terms)),
                    "score": scores[chunk_id],
                    "vector_rank": vector[chunk_id][0],
                    "vector_score": vector[chunk_id][1],
                    "bm25_rank": bm[0] if bm else None,
                    "bm25_score": bm[1] if bm else None,
                }
            )
            if len(results) == limit:
                break
        return results

    return {
        "query": query,
        "terms": terms,
        "bm25_hits": len(bm25),
        "vector": to_files({i: score for i, (_, score) in vector.items()}),
        "hybrid": to_files(rrf((vector, 1.0), (bm25, bm25_weight))),
    }
