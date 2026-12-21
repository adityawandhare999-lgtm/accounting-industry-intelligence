"""Multi-layer deduplication and event clustering engine."""

from __future__ import annotations

import hashlib
import re
from difflib import SequenceMatcher
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]+", " ", (text or "").lower()).strip()


def _cluster_id(title: str) -> str:
    tokens = sorted(set(w for w in _norm(title).split() if len(w) > 3))[:8]
    return hashlib.md5((" ".join(tokens) or _norm(title)).encode("utf-8")).hexdigest()[:12]


class Deduplicator:
    """Detects exact URL, content hash, fuzzy title, and TF-IDF semantic duplicates."""

    def __init__(self, title_threshold: float = 0.84, tfidf_threshold: float = 0.74, cluster_threshold: float = 0.45) -> None:
        self.title_threshold = title_threshold
        self.tfidf_threshold = tfidf_threshold
        self.cluster_threshold = cluster_threshold

    def check_duplicate(
        self,
        candidate: dict[str, Any],
        recent_articles: list[dict[str, Any]],
        store: Any | None = None,
    ) -> dict[str, Any]:
        if store is not None:
            ex_url = store.get_article_by_canonical_url(candidate["canonical_url"])
            if ex_url:
                return {
                    "exists_exact": True,
                    "is_duplicate": True,
                    "duplicate_of_id": ex_url["id"],
                    "event_cluster_id": ex_url.get("event_cluster_id") or _cluster_id(candidate["title"]),
                    "similarity": 1.0,
                }
            ex_hash = store.get_article_by_content_hash(candidate["content_hash"])
            if ex_hash:
                return {
                    "exists_exact": False,
                    "is_duplicate": True,
                    "duplicate_of_id": ex_hash["id"],
                    "event_cluster_id": ex_hash.get("event_cluster_id") or _cluster_id(candidate["title"]),
                    "similarity": 1.0,
                }

        cand_title = _norm(candidate["title"])
        cand_text = f"{candidate['title']} {candidate.get('content_summary', '')}".strip()
        best_sim = 0.0
        best_match: dict[str, Any] | None = None

        for ex in recent_articles:
            ex_title = _norm(ex.get("title", ""))
            if not ex_title:
                continue
            ratio = SequenceMatcher(None, cand_title, ex_title).ratio()
            if ratio > best_sim:
                best_sim = ratio
                best_match = ex

        if recent_articles and best_sim < self.title_threshold:
            corpus = [f"{r.get('title','')} {r.get('content_summary','')}".strip() for r in recent_articles]
            try:
                vec = TfidfVectorizer(stop_words="english", max_features=1500)
                mat = vec.fit_transform([cand_text, *corpus])
                sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
                if len(sims) > 0:
                    idx = int(sims.argmax())
                    if float(sims[idx]) > best_sim:
                        best_sim = float(sims[idx])
                        best_match = recent_articles[idx]
            except ValueError:
                pass

        is_dup = False
        dup_of_id = None
        cluster = _cluster_id(candidate["title"])
        if best_match is not None:
            if best_sim >= self.title_threshold or best_sim >= self.tfidf_threshold:
                is_dup = True
                dup_of_id = best_match.get("duplicate_of_id") or best_match.get("id")
                cluster = best_match.get("event_cluster_id") or _cluster_id(best_match["title"])
            elif best_sim >= self.cluster_threshold:
                cluster = best_match.get("event_cluster_id") or _cluster_id(best_match["title"])

        return {
            "exists_exact": False,
            "is_duplicate": is_dup,
            "duplicate_of_id": dup_of_id,
            "event_cluster_id": cluster,
            "similarity": round(best_sim, 3),
        }
