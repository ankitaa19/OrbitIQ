import time
import hashlib
import json
from pathlib import Path
import numpy as np
import faiss
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class RetrievalEngine:
    def __init__(self, chunks: list[dict], model_name: str, index_dir: Path | None = None, model=None, model_revision: str = "main"):
        self.chunks = chunks
        self.model_name = model_name
        self.model_revision = model_revision
        self.index_dir = index_dir
        self.texts = [c["chunk_text"] for c in chunks]
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.tfidf = self.vectorizer.fit_transform(self.texts) if self.texts else None
        self.model = model
        self.index = None
        self.index_error = None
        self.embedding_error = None
        if chunks:
            try:
                if self.model is None:
                    from sentence_transformers import SentenceTransformer
                    self.model = SentenceTransformer(model_name, revision=model_revision)
                self.index = self._load_or_build_index()
            except Exception as e:
                self.embedding_error = str(e)

    def _fingerprint(self) -> str:
        content = json.dumps({"model": self.model_name, "model_revision":self.model_revision, "chunks": self.chunks}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(content.encode()).hexdigest()

    def _load_or_build_index(self):
        if self.index_dir is None:
            return self._build_index()
        self.index_dir.mkdir(parents=True, exist_ok=True)
        index_file = self.index_dir / "chunks.faiss"
        meta_file = self.index_dir / "chunks.metadata.json"
        fingerprint = self._fingerprint()
        if index_file.exists() and meta_file.exists():
            try:
                metadata = json.loads(meta_file.read_text(encoding="utf-8"))
                if metadata.get("fingerprint") == fingerprint and metadata.get("model_name")==self.model_name and metadata.get("model_revision")==self.model_revision:
                    loaded = faiss.read_index(str(index_file))
                    stored_chunks=metadata.get("chunks")
                    stored_ids=[c.get("chunk_id") for c in stored_chunks] if isinstance(stored_chunks,list) else []
                    if loaded.ntotal == len(self.chunks) and stored_ids == metadata.get("chunk_ids") and len(stored_chunks)==len(self.chunks):
                        self.chunks=stored_chunks
                        self.texts=[c["chunk_text"] for c in stored_chunks]
                        return loaded
            except Exception:
                # A corrupt or stale artifact is rebuilt from the source chunks.
                pass
        index = self._build_index()
        faiss.write_index(index, str(index_file))
        metadata = {"fingerprint": fingerprint, "model_name": self.model_name, "model_revision":self.model_revision, "chunk_ids": [c["chunk_id"] for c in self.chunks], "chunks": self.chunks}
        tmp = meta_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
        tmp.replace(meta_file)
        return index

    def _build_index(self):
        vectors = self.model.encode(self.texts, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)
        vectors = np.asarray(vectors, dtype="float32")
        faiss.normalize_L2(vectors)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        return index

    def search(self, query: str, top_k: int = 5, method: str = "dense") -> dict:
        if method not in ("tfidf", "dense", "both", "hybrid"):
            raise ValueError(f"Unsupported retrieval method: {method}")
        out = {}
        if method in ("tfidf", "both", "hybrid"):
            t0 = time.perf_counter()
            if self.tfidf is not None:
                q = self.vectorizer.transform([query])
                scores = cosine_similarity(q, self.tfidf).ravel()
                ids = np.argsort(scores)[::-1][:top_k]
                out["tfidf"] = {"latency_ms": round((time.perf_counter()-t0)*1000, 2), "results": [self._result(int(i), float(scores[i])) for i in ids if scores[i] > 0]}
            else: out["tfidf"] = {"latency_ms": 0, "results": []}
        if method in ("dense", "both", "hybrid"):
            t0 = time.perf_counter()
            if self.model is not None and self.index is not None:
                q = self.model.encode([query], normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True).astype("float32")
                faiss.normalize_L2(q)
                scores, ids = self.index.search(q, min(top_k, len(self.chunks)))
                out["dense"] = {"latency_ms": round((time.perf_counter()-t0)*1000, 2), "results": [self._result(int(i), float(score)) for i, score in zip(ids[0], scores[0]) if i >= 0]}
            else: out["dense"] = {"latency_ms": 0, "results": [], "available": False, "detail": self.embedding_error or "Dense model unavailable"}
        if method == "hybrid":
            # Fuse chunk-level rankings so citations retain their original chunk metadata.
            # RRF is robust to incompatible score scales between TF-IDF and cosine similarity.
            rrf_k = 60
            fused: dict[str, float] = {}
            rows: dict[str, dict] = {}
            for method_name in ("tfidf", "dense"):
                for rank, row in enumerate(out[method_name]["results"], start=1):
                    cid = row["chunk_id"]
                    fused[cid] = fused.get(cid, 0.0) + 1.0 / (rrf_k + rank)
                    rows.setdefault(cid, row)
            ranked = sorted(fused, key=lambda cid: (-fused[cid], cid))[:top_k]
            out["hybrid"] = {
                "latency_ms": round(out["tfidf"]["latency_ms"] + out["dense"]["latency_ms"], 2),
                "fusion": "reciprocal_rank_fusion",
                "rrf_k": rrf_k,
                "available": self.index is not None,
                "results": [{**rows[cid], "score": round(fused[cid], 6)} for cid in ranked],
            }
        return out

    def _result(self, i: int, score: float) -> dict:
        c = self.chunks[i]
        return {**c, "score": round(score, 4)}
