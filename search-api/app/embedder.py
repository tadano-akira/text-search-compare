import threading

import numpy as np
from sentence_transformers import SentenceTransformer

from . import config


class Embedder:
    def __init__(self) -> None:
        self._model = SentenceTransformer(config.EMBED_MODEL, device="cpu")
        self._lock = threading.Lock()

    def _encode(self, texts: list[str]) -> list[bytes]:
        with self._lock:
            vectors = self._model.encode(texts, batch_size=8, normalize_embeddings=True)
        return [v.astype(np.float32).tobytes() for v in vectors]

    def documents(self, texts: list[str]) -> list[bytes]:
        return self._encode([config.DOC_PREFIX + t for t in texts])

    def query(self, text: str) -> bytes:
        return self._encode([config.QUERY_PREFIX + text])[0]
