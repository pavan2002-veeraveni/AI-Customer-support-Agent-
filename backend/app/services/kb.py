"""Knowledge Base ingestion, chunking, embedding, cosine retrieval, and Recall@3 evaluation.

Supports two explicit modes:
- AI_MODE=live: Uses OpenAI `text-embedding-3-small`. Raises KBServiceError if unavailable.
- AI_MODE=test: Uses deterministic local TF-IDF (word + weighted title/keyword) cosine similarity
  computed with NumPy over the real Markdown knowledge articles. Never fabricates results.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import ArticleEmbedding, KnowledgeArticle


class KBServiceError(RuntimeError):
    """Raised when live OpenAI embedding service is requested but unavailable."""


STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "to", "of",
    "in", "on", "for", "with", "at", "by", "from", "as", "it", "this", "that", "and",
    "or", "but", "if", "not", "can", "could", "do", "does", "did", "i", "my", "me",
    "we", "our", "you", "your", "they", "their", "have", "has", "had", "will", "would",
    "should", "what", "how", "when", "where", "why", "who", "am", "about", "into",
}

# Domain synonym expansion used in improved (v2) retrieval mode for measurable evaluation gains
SYNONYM_MAP: dict[str, list[str]] = {
    "bill": ["invoice", "charge", "billing", "receipt"],
    "receipt": ["invoice", "billing", "statement"],
    "double": ["duplicate", "twice"],
    "twice": ["duplicate", "double"],
    "card": ["payment", "credit", "declined"],
    "declined": ["failed", "payment", "retry"],
    "signin": ["login", "password", "sso"],
    "sign": ["login", "password", "sso"],
    "forgot": ["reset", "password", "recovery"],
    "mfa": ["2fa", "authenticator", "totp"],
    "2fa": ["mfa", "authenticator", "totp"],
    "locked": ["lockout", "backup", "2fa"],
    "okta": ["sso", "saml", "oidc"],
    "saml": ["sso", "oidc"],
    "money": ["refund", "back"],
    "reimburse": ["refund", "eligible"],
    "reimbursement": ["refund", "eligible"],
    "cancel": ["cancellation", "stop", "renewal"],
    "quit": ["cancel", "cancellation"],
    "stop": ["cancel", "pause", "renewal"],
    "seat": ["user", "license", "proration"],
    "seats": ["user", "license", "proration"],
    "teammate": ["invite", "member", "role"],
    "colleague": ["invite", "member", "role"],
    "throttle": ["429", "rate", "limit"],
    "throttled": ["429", "rate", "limit"],
    "white": ["blank", "screen", "crash"],
    "freeze": ["crash", "bug", "dashboard"],
    "frozen": ["crash", "bug", "dashboard"],
    "callback": ["webhook", "hmac", "signature"],
    "outage": ["downtime", "down", "503", "sla"],
    "down": ["outage", "downtime", "503"],
    "upload": ["csv", "import", "file"],
    "slack": ["integration", "sync", "oauth"],
    "jira": ["integration", "sync", "oauth"],
    "secret": ["api", "key", "token", "rotate"],
    "token": ["api", "key", "rotate"],
    "hours": ["support", "coverage", "sla"],
    "privacy": ["gdpr", "export", "delete"],
    "erase": ["gdpr", "delete", "account"],
}


def _tokenize(text: str, *, expand_synonyms: bool = False) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", (text or "").lower())
    raw = [t for t in cleaned.split() if len(t) > 1 and t not in STOPWORDS]
    tokens: list[str] = []
    for tok in raw:
        tokens.append(tok)
        # Lightweight stemming for common English suffixes
        if tok.endswith("ing") and len(tok) > 5:
            tokens.append(tok[:-3])
        elif tok.endswith("ed") and len(tok) > 4:
            tokens.append(tok[:-2])
        elif tok.endswith("es") and len(tok) > 4:
            tokens.append(tok[:-2])
        elif tok.endswith("s") and len(tok) > 3 and not tok.endswith("ss"):
            tokens.append(tok[:-1])
        if expand_synonyms and tok in SYNONYM_MAP:
            tokens.extend(SYNONYM_MAP[tok])
    return tokens


def chunk_markdown(content: str, max_chars: int = 750, overlap: int = 120) -> list[str]:
    """Split a Markdown article into overlapping semantic chunks respecting sections."""
    sections = re.split(r"\n(?=##\s)", content.strip())
    chunks: list[str] = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec) <= max_chars:
            chunks.append(sec)
        else:
            start = 0
            while start < len(sec):
                end = min(len(sec), start + max_chars)
                piece = sec[start:end].strip()
                if piece:
                    chunks.append(piece)
                if end >= len(sec):
                    break
                start = max(end - overlap, start + 1)
    return chunks or [content[:max_chars]]


def parse_markdown_article(article_id: str, raw_text: str) -> dict[str, str]:
    """Extract title, category, keywords, and clean body from Markdown article."""
    lines = raw_text.splitlines()
    title = article_id.replace("-", " ").title()
    category = "general"
    keywords = ""
    for line in lines[:10]:
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.lower().startswith("category:"):
            category = line.split(":", 1)[1].strip().lower()
        elif line.lower().startswith("keywords:"):
            keywords = line.split(":", 1)[1].strip()
    return {
        "article_id": article_id,
        "title": title,
        "category": category,
        "keywords": keywords,
        "content": raw_text.strip(),
    }


@dataclass
class KBChunk:
    article_id: str
    title: str
    category: str
    keywords: str
    chunk_index: int
    text: str
    indexed_text: str


class KnowledgeBaseEngine:
    """In-memory + DB-synced vector retrieval engine supporting live OpenAI and local TF-IDF."""

    def __init__(
        self,
        kb_dir: Path | None = None,
        *,
        mode: str | None = None,
        use_improvement: bool = True,
    ):
        settings = get_settings()
        self.kb_dir = kb_dir or settings.KB_DIR
        self.mode = (mode or settings.AI_MODE).lower()
        self.use_improvement = use_improvement
        self.embedding_model = (
            settings.OPENAI_EMBEDDING_MODEL if self.mode == "live" else ("local-tfidf-v2" if use_improvement else "local-tfidf-v1")
        )

        self.articles: dict[str, dict[str, str]] = {}
        self.chunks: list[KBChunk] = []
        self._vocab: dict[str, int] = {}
        self._idf: np.ndarray = np.array([], dtype=np.float32)
        self._matrix: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self._openai_client: Any = None
        self._loaded = False

    def _ensure_openai_client(self) -> Any:
        settings = get_settings()
        if not settings.OPENAI_API_KEY:
            raise KBServiceError(
                "OPENAI_API_KEY is not configured while AI_MODE=live. Set OPENAI_API_KEY or switch AI_MODE=test."
            )
        if self._openai_client is None:
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
        return self._openai_client

    def _openai_embed(self, texts: list[str]) -> np.ndarray:
        settings = get_settings()
        client = self._ensure_openai_client()
        try:
            resp = client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=texts)
            vecs = np.array([d.embedding for d in resp.data], dtype=np.float32)
            return vecs
        except Exception as exc:
            raise KBServiceError(f"OpenAI embedding call failed: {exc}") from exc

    def _load_articles_from_disk(self) -> None:
        self.articles.clear()
        self.chunks.clear()
        if not self.kb_dir.exists():
            return
        for md_path in sorted(self.kb_dir.glob("*.md")):
            parsed = parse_markdown_article(md_path.stem, md_path.read_text(encoding="utf-8"))
            self.articles[parsed["article_id"]] = parsed
            raw_chunks = chunk_markdown(parsed["content"]) if self.use_improvement else [parsed["content"][:1800]]
            for idx, chunk_text in enumerate(raw_chunks):
                if self.use_improvement:
                    # Boost title & keywords explicitly in indexed text (v2 improvement)
                    indexed = f"{parsed['title']} {parsed['title']} {parsed['keywords']} {parsed['keywords']} {parsed['category']} {chunk_text}"
                else:
                    indexed = chunk_text
                self.chunks.append(
                    KBChunk(
                        article_id=parsed["article_id"],
                        title=parsed["title"],
                        category=parsed["category"],
                        keywords=parsed["keywords"],
                        chunk_index=idx,
                        text=chunk_text,
                        indexed_text=indexed,
                    )
                )

    def _build_local_tfidf_index(self) -> None:
        if not self.chunks:
            self._vocab = {}
            self._idf = np.array([], dtype=np.float32)
            self._matrix = np.zeros((0, 0), dtype=np.float32)
            return

        doc_tokens = [_tokenize(c.indexed_text, expand_synonyms=False) for c in self.chunks]
        df: Counter[str] = Counter()
        for toks in doc_tokens:
            for unique_tok in set(toks):
                df[unique_tok] += 1

        self._vocab = {tok: i for i, tok in enumerate(sorted(df.keys()))}
        n_docs = len(doc_tokens)
        n_terms = len(self._vocab)
        self._idf = np.zeros(n_terms, dtype=np.float32)
        for tok, idx in self._vocab.items():
            self._idf[idx] = math.log((n_docs + 1) / (df[tok] + 1)) + 1.0

        mat = np.zeros((n_docs, n_terms), dtype=np.float32)
        for doc_i, toks in enumerate(doc_tokens):
            counts = Counter(toks)
            for tok, cnt in counts.items():
                col = self._vocab[tok]
                tf = 1.0 + math.log(cnt)
                mat[doc_i, col] = tf * self._idf[col]
            norm = float(np.linalg.norm(mat[doc_i]))
            if norm > 0:
                mat[doc_i] /= norm
        self._matrix = mat

    def _encode_local_query(self, query: str) -> np.ndarray:
        toks = _tokenize(query, expand_synonyms=self.use_improvement)
        vec = np.zeros(len(self._vocab), dtype=np.float32)
        counts = Counter(toks)
        for tok, cnt in counts.items():
            idx = self._vocab.get(tok)
            if idx is not None:
                vec[idx] = (1.0 + math.log(cnt)) * self._idf[idx]
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def build_index(self, force: bool = False) -> None:
        if self._loaded and not force:
            return
        self._load_articles_from_disk()
        if not self.chunks:
            self._loaded = True
            return
        if self.mode == "live":
            self._matrix = self._openai_embed([c.indexed_text[:2000] for c in self.chunks])
            norms = np.linalg.norm(self._matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            self._matrix = self._matrix / norms
        else:
            self._build_local_tfidf_index()
        self._loaded = True

    def sync_to_database(self, db: Session) -> int:
        """Persist KB articles and chunk embeddings into SQLAlchemy database."""
        self.build_index(force=True)
        synced = 0
        for article_id, meta in self.articles.items():
            existing = db.query(KnowledgeArticle).filter_by(article_id=article_id).first()
            if existing:
                existing.title = meta["title"]
                existing.category = meta["category"]
                existing.content = meta["content"]
                existing.is_active = True
                article_row = existing
            else:
                article_row = KnowledgeArticle(
                    article_id=article_id,
                    title=meta["title"],
                    category=meta["category"],
                    content=meta["content"],
                    version="1.0",
                    is_active=True,
                )
                db.add(article_row)
            db.flush()

            # Replace embeddings for this model
            db.query(ArticleEmbedding).filter_by(
                article_pk=article_row.id, model_name=self.embedding_model
            ).delete()
            for idx, chunk in enumerate(self.chunks):
                if chunk.article_id != article_id:
                    continue
                vec_list = (
                    [round(float(v), 5) for v in self._matrix[idx][:64]]
                    if self._matrix.shape[0] > idx
                    else []
                )
                db.add(
                    ArticleEmbedding(
                        article_pk=article_row.id,
                        chunk_index=chunk.chunk_index,
                        chunk_text=chunk.text[:1000],
                        vector_json=json.dumps(vec_list),
                        model_name=self.embedding_model,
                    )
                )
            synced += 1
        db.commit()
        return synced

    def load_from_articles_list(self, articles: list[dict[str, str]]) -> None:
        """Rebuild index from an in-memory/DB list of articles (used after API CRUD)."""
        self.articles.clear()
        self.chunks.clear()
        for art in articles:
            aid = art["article_id"]
            parsed = parse_markdown_article(aid, art["content"])
            parsed["title"] = art.get("title") or parsed["title"]
            parsed["category"] = art.get("category") or parsed["category"]
            self.articles[aid] = parsed
            raw_chunks = chunk_markdown(parsed["content"]) if self.use_improvement else [parsed["content"][:1800]]
            for idx, chunk_text in enumerate(raw_chunks):
                indexed = (
                    f"{parsed['title']} {parsed['title']} {parsed['keywords']} {parsed['keywords']} {parsed['category']} {chunk_text}"
                    if self.use_improvement
                    else chunk_text
                )
                self.chunks.append(
                    KBChunk(
                        article_id=aid,
                        title=parsed["title"],
                        category=parsed["category"],
                        keywords=parsed["keywords"],
                        chunk_index=idx,
                        text=chunk_text,
                        indexed_text=indexed,
                    )
                )
        if self.mode == "live" and self.chunks:
            self._matrix = self._openai_embed([c.indexed_text[:2000] for c in self.chunks])
            norms = np.linalg.norm(self._matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            self._matrix = self._matrix / norms
        else:
            self._build_local_tfidf_index()
        self._loaded = True

    def search(self, query: str, k: int = 3) -> list[dict[str, Any]]:
        """Retrieve top-K unique articles ranked by cosine similarity."""
        self.build_index()
        if not self.chunks or self._matrix.shape[0] == 0:
            return []

        if self.mode == "live":
            q = self._openai_embed([query])[0]
            q_norm = float(np.linalg.norm(q))
            if q_norm > 0:
                q = q / q_norm
            sims = self._matrix @ q
        else:
            q = self._encode_local_query(query)
            if float(np.linalg.norm(q)) == 0:
                return []
            sims = self._matrix @ q

        order = np.argsort(sims)[::-1]
        best_by_article: dict[str, dict[str, Any]] = {}
        for idx in order:
            chunk = self.chunks[int(idx)]
            score = round(float(sims[int(idx)]), 4)
            # In improved v2 mode, apply small exact-keyword title bonus when lexical match exists
            if self.use_improvement and score > 0:
                q_low = (query or "").lower()
                kw_tokens = [w.strip().lower() for w in chunk.keywords.split(",") if w.strip()]
                if any(kw and kw in q_low for kw in kw_tokens):
                    score = round(min(0.99, score + 0.14), 4)
                elif any(tok in chunk.title.lower() for tok in _tokenize(query)):
                    score = round(min(0.99, score + 0.06), 4)
            prev = best_by_article.get(chunk.article_id)
            if prev is None or score > prev["score"]:
                best_by_article[chunk.article_id] = {
                    "id": chunk.article_id,
                    "title": chunk.title,
                    "category": chunk.category,
                    "score": score,
                    "text": chunk.text[:600],
                    "chunk_index": chunk.chunk_index,
                    "model": self.embedding_model,
                }

        ranked = sorted(best_by_article.values(), key=lambda x: x["score"], reverse=True)
        return ranked[:k]

    def recall_at_k(self, labelled_queries: list[tuple[str, str]], k: int = 3) -> dict[str, Any]:
        """Measure recall@k against (query, expected_article_id) pairs."""
        hits = 0
        details = []
        for query, expected_id in labelled_queries:
            results = self.search(query, k=k)
            found_ids = [r["id"] for r in results]
            hit = expected_id in found_ids
            if hit:
                hits += 1
            details.append(
                {
                    "query": query,
                    "expected": expected_id,
                    "retrieved": [{"id": r["id"], "score": r["score"]} for r in results],
                    "hit": hit,
                }
            )
        total = len(labelled_queries) or 1
        return {
            "k": k,
            "mode": self.mode,
            "model": self.embedding_model,
            "total": len(labelled_queries),
            "hits": hits,
            "recall_at_k": round(hits / total, 4),
            "details": details,
        }


_default_engine: KnowledgeBaseEngine | None = None


def get_kb_engine(force_reload: bool = False) -> KnowledgeBaseEngine:
    global _default_engine
    if _default_engine is None or force_reload:
        _default_engine = KnowledgeBaseEngine(use_improvement=True)
        _default_engine.build_index(force=force_reload)
    return _default_engine


def retrieve(query: str, k: int | None = None) -> str:
    """Topic 8 required retrieve tool returning JSON array of {id, title, score, text}."""
    settings = get_settings()
    engine = get_kb_engine()
    results = engine.search(query, k=k or settings.RETRIEVAL_TOP_K)
    return json.dumps(results, ensure_ascii=False)
