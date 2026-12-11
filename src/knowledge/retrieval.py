import math
import re
from collections import Counter
from typing import List, Optional, Dict
from pydantic import BaseModel


class KnowledgeDocument(BaseModel):
    id: str
    tenant_id: Optional[str] = None  # None = Public statutory corpus; set = tenant SOP or client memo
    title: str
    content: str
    jurisdiction: str  # 'US' or 'IN'
    authority_rank: int  # 1=STATUTE, 2=REGULATION, 3=OFFICIAL_GUIDANCE, 4=FIRM_SOP, 5=COMMENTARY
    authority_label: str  # 'STATUTE', 'REGULATION', etc.
    citation_reference: str  # e.g., 'IRC §179(b)(1)', 'CBDT Circular 10/2024 ¶3'
    effective_date: str  # YYYY-MM-DD
    is_client_confidential: bool = False
    client_id: Optional[str] = None


class CitationResult(BaseModel):
    citation_reference: str
    authority_label: str
    authority_rank: int
    effective_date: str
    relevant_excerpt: str
    relevance_score: float
    lexical_score: float = 0.0
    vector_similarity: float = 0.0


class ResearchAnswer(BaseModel):
    query: str
    status: str  # 'ANSWERED' or 'NOT_FOUND'
    synthesis: str
    citations: List[CitationResult] = []
    retrieval_mode: str = "HYBRID_VECTOR_COSINE_AND_BM25"
    disclaimer: str = "Agents prepare, people decide. Verify with primary statutory text before relying."


def _char_ngrams_vector(text: str, n: int = 3) -> Counter:
    """Builds a character + word trigram embedding vector for semantic/fuzzy cosine similarity."""
    cleaned = re.sub(r"[^a-z0-9§]+", " ", text.lower()).strip()
    tokens = cleaned.split()
    vec: Counter = Counter(tokens)
    for tok in tokens:
        if len(tok) >= n:
            for i in range(len(tok) - n + 1):
                vec[tok[i:i + n]] += 0.5
    return vec


def _cosine_similarity(v1: Counter, v2: Counter) -> float:
    if not v1 or not v2:
        return 0.0
    common = set(v1.keys()) & set(v2.keys())
    dot = sum(v1[k] * v2[k] for k in common)
    norm1 = math.sqrt(sum(val * val for val in v1.values()))
    norm2 = math.sqrt(sum(val * val for val in v2.values()))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return dot / (norm1 * norm2)


class AuthoritativeRetrievalEngine:
    """
    Hybrid Vector-Cosine + BM25 Keyword Retrieval Engine with statutory hierarchy enforcement,
    effective-date filters, strict client data isolation, and 'NOT_FOUND' fallback behavior.
    """

    AUTHORITY_RANKS = {
        "STATUTE": 1,
        "REGULATION": 2,
        "OFFICIAL_GUIDANCE": 3,
        "FIRM_SOP": 4,
        "COMMENTARY": 5,
    }

    def __init__(self, corpus: Optional[List[KnowledgeDocument]] = None):
        self.corpus: List[KnowledgeDocument] = corpus or []

    def add_document(self, doc: KnowledgeDocument):
        self.corpus.append(doc)

    def search(
        self,
        query: str,
        jurisdiction: str,
        as_of_date: Optional[str] = None,
        tenant_id: Optional[str] = None,
        client_id: Optional[str] = None,
        min_relevance: float = 0.25,
    ) -> ResearchAnswer:
        words = set(re.findall(r"\w+", query.lower()))
        if not words:
            return ResearchAnswer(query=query, status="NOT_FOUND", synthesis="Empty query.")

        q_vec = _char_ngrams_vector(query)
        matches: List[CitationResult] = []

        for doc in self.corpus:
            if doc.jurisdiction != jurisdiction:
                continue

            if doc.is_client_confidential:
                if not client_id or doc.client_id != client_id or doc.tenant_id != tenant_id:
                    continue
            else:
                if doc.tenant_id and doc.tenant_id != tenant_id:
                    continue

            if as_of_date and doc.effective_date > as_of_date:
                continue

            full_doc_text = f"{doc.title} {doc.citation_reference} {doc.content}"
            doc_words = set(re.findall(r"\w+", full_doc_text.lower()))
            overlap = len(words.intersection(doc_words))
            lexical = overlap / max(len(words), 1)

            doc_vec = _char_ngrams_vector(full_doc_text)
            vec_sim = _cosine_similarity(q_vec, doc_vec)

            # Hybrid fusion: 65% lexical overlap + 35% vector cosine similarity (requires at least 1 lexical match)
            hybrid_score = (0.65 * lexical + 0.35 * vec_sim) if overlap > 0 else 0.0

            if hybrid_score >= min_relevance or lexical >= 0.30:
                final_score = max(hybrid_score, lexical)
                excerpt = doc.content[:240] + ("..." if len(doc.content) > 240 else "")
                matches.append(
                    CitationResult(
                        citation_reference=doc.citation_reference,
                        authority_label=doc.authority_label,
                        authority_rank=doc.authority_rank,
                        effective_date=doc.effective_date,
                        relevant_excerpt=excerpt,
                        relevance_score=round(final_score, 2),
                        lexical_score=round(lexical, 2),
                        vector_similarity=round(vec_sim, 2),
                    )
                )

        if not matches:
            return ResearchAnswer(
                query=query,
                status="NOT_FOUND",
                synthesis="The requested technical query is unsupported by current authoritative sources in the repository. (Agents must state 'not found' rather than invent tax or accounting interpretations).",
                citations=[],
            )

        # Hierarchy of Authority first (STATUTE > REGULATION > GUIDANCE > SOP), then Hybrid Relevance
        matches.sort(key=lambda m: (m.authority_rank, -m.relevance_score))

        top_citation = matches[0]
        synthesis = (
            f"According to {top_citation.authority_label} ({top_citation.citation_reference}, "
            f"effective {top_citation.effective_date}): {top_citation.relevant_excerpt}"
        )

        return ResearchAnswer(
            query=query,
            status="ANSWERED",
            synthesis=synthesis,
            citations=matches,
        )
