import os
from pathlib import Path

DOC_DIR = Path(os.getenv("DOC_DIR", "/doc"))
DB_PATH = Path(os.getenv("DB_PATH", "/data/search.db"))
STATIC_DIR = Path(os.getenv("STATIC_DIR", "/srv/static"))
EXTENSIONS = {".txt", ".md"}

EMBED_MODEL = os.getenv("EMBED_MODEL", "cl-nagoya/ruri-v3-130m")
# Ruri v3 は用途別の接頭辞を前提に学習されている。モデルを変えたらここも変える
QUERY_PREFIX = os.getenv("QUERY_PREFIX", "検索クエリ: ")
DOC_PREFIX = os.getenv("DOC_PREFIX", "検索文書: ")

CHUNK_CHARS = int(os.getenv("CHUNK_CHARS", "400"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "80"))
RRF_K = int(os.getenv("RRF_K", "60"))
