"""文字コード判定・チャンク分割・BM25 用の形態素解析。"""

import re
import threading

from sudachipy import Dictionary, SplitMode

# 検索語として意味を持たない品詞
_STOP_POS = {"助詞", "助動詞", "補助記号", "空白", "接続詞"}
# 文法的な役割だけの形式名詞・補助的な語。ひらがな表記のときだけ除く
_STOP_SURFACE = {"こと", "もの", "とき", "ため", "よう", "そう", "ところ", "はず", "わけ"}
_WORD = re.compile(r"\w")
_SENTENCE = re.compile(r"[^。！？\n]*(?:[。！？]+|\n+|$)")
_SUDACHI_MAX_BYTES = 40_000  # Sudachi の上限は約 49KB

_dictionary = Dictionary()
_local = threading.local()


def decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp932"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("UTF-8 でも Shift_JIS でも読めません")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def chunk(text: str, size: int, overlap: int) -> list[str]:
    """文の境界を優先して size 文字程度に分割する。隣同士は overlap 文字まで重ねる。"""
    sentences: list[str] = []
    for m in _SENTENCE.finditer(text):
        s = m.group()
        # 句点のない長文は size で強制的に切る
        sentences += [s[i : i + size] for i in range(0, len(s), size)]

    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for s in sentences:
        if current and length + len(s) > size:
            chunks.append("".join(current))
            tail: list[str] = []
            tail_len = 0
            for prev in reversed(current):
                if tail_len + len(prev) > overlap or tail_len + len(prev) + len(s) > size:
                    break
                tail.insert(0, prev)
                tail_len += len(prev)
            current, length = tail, tail_len
        current.append(s)
        length += len(s)
    if current:
        chunks.append("".join(current))
    return [c.strip() for c in chunks if c.strip()]


def tokenize(text: str) -> list[tuple[str, int, int]]:
    """(正規化した語, 開始位置, 終了位置) を返す。助詞などは除く。"""
    if len(text.encode("utf-8")) > _SUDACHI_MAX_BYTES:
        raise ValueError("テキストが長すぎます")
    tokenizer = getattr(_local, "tokenizer", None)
    if tokenizer is None:
        tokenizer = _local.tokenizer = _dictionary.create()
    result = []
    for m in tokenizer.tokenize(text, SplitMode.A):
        pos = m.part_of_speech()
        # 「する」「ある」「いる」などはどの文書にも出るので除く
        if pos[0] in _STOP_POS or (pos[0] == "動詞" and pos[1] == "非自立可能"):
            continue
        if m.surface() in _STOP_SURFACE:
            continue
        term = "".join(m.normalized_form().lower().split())
        if _WORD.search(term):
            result.append((term, m.begin(), m.end()))
    return result
