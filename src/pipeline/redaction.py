import re
from typing import Dict, List, Any, Optional, Tuple
from pydantic import BaseModel, Field


class TokenSpan(BaseModel):
    token: str
    original_value: str
    pii_type: str
    start: int
    end: int
    bounding_box: Optional[Dict[str, float]] = None


class PIIMaskResult(BaseModel):
    redacted_text: str
    token_vault: Dict[str, str]  # token -> original
    tokens_by_type: Dict[str, List[str]] = Field(default_factory=dict)  # pii_type -> [token, ...]
    spans: List[TokenSpan] = Field(default_factory=list)


class LayoutAwarePIIRedactor:
    """
    Layout-aware PII Redaction and Tokenization Engine.
    - Orders patterns from longest/most-specific (e.g. 15-char GSTIN) to shorter (10-char PAN)
      and resolves overlapping spans so nested identifiers never garble tokens.
    - Requires context keywords for raw 8-17 digit bank accounts so amounts/dates are not false-flagged.
    - Tracks typed token lists so downstream extractors look up tokens by semantic PII type.
    """

    # Ordered from most specific / longest to least specific
    ORDERED_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("INDIAN_GSTIN", re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b")),
        ("INDIAN_AADHAAR", re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")),
        ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\bSSN[:\s#]*(\d{9})\b", re.I)),
        ("EIN", re.compile(r"\b\d{2}-\d{7}\b")),
        ("INDIAN_PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b")),
        ("US_PHONE", re.compile(r"(?:\+1[-.\s]?)?\(\d{3}\)[-.\s]?\d{3}[-.\s]?\d{4}\b|\b\d{3}-\d{3}-\d{4}\b")),
        (
            "BANK_ACCOUNT",
            re.compile(r"\b(?:acct|account|routing|iban)(?:\s*(?:no\.?|number|#|:))*\s*(\d{8,17})\b", re.I),
        ),
    ]

    @classmethod
    def redact(
        cls,
        text: str,
        bounding_boxes: Optional[List[Dict[str, Any]]] = None
    ) -> PIIMaskResult:
        candidate_spans: List[Tuple[int, int, str, str]] = []

        for pii_type, pattern in cls.ORDERED_PATTERNS:
            for match in pattern.finditer(text):
                if match.lastindex and match.group(match.lastindex):
                    start, end = match.span(match.lastindex)
                    val = match.group(match.lastindex).strip()
                else:
                    start, end = match.span()
                    val = match.group(0).strip()
                candidate_spans.append((start, end, pii_type, val))

        # Resolve overlapping spans: sort by start asc, then length desc (longest match wins)
        candidate_spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))
        accepted: List[Tuple[int, int, str, str]] = []
        last_end = -1
        for start, end, pii_type, val in candidate_spans:
            if start >= last_end:
                accepted.append((start, end, pii_type, val))
                last_end = end

        token_vault: Dict[str, str] = {}
        tokens_by_type: Dict[str, List[str]] = {}
        spans: List[TokenSpan] = []
        type_counters: Dict[str, int] = {}

        for start, end, pii_type, val in accepted:
            count = type_counters.get(pii_type, 0) + 1
            type_counters[pii_type] = count
            token = f"[{pii_type}_TOKEN_{count}]"
            token_vault[token] = val
            tokens_by_type.setdefault(pii_type, []).append(token)

            matched_bbox = None
            if bounding_boxes:
                for b in bounding_boxes:
                    if b.get("text") and val in b.get("text"):
                        matched_bbox = b.get("box")
                        break

            spans.append(
                TokenSpan(
                    token=token,
                    original_value=val,
                    pii_type=pii_type,
                    start=start,
                    end=end,
                    bounding_box=matched_bbox,
                )
            )

        # Replace from right to left so character offsets remain valid
        working_text = text
        for s in sorted(spans, key=lambda sp: sp.start, reverse=True):
            working_text = working_text[: s.start] + s.token + working_text[s.end :]

        return PIIMaskResult(
            redacted_text=working_text,
            token_vault=token_vault,
            tokens_by_type=tokens_by_type,
            spans=spans,
        )

    @classmethod
    def rehydrate(cls, target: Any, token_vault: Dict[str, str]) -> Any:
        """Recursively replaces tokens with original values for authorized verification."""
        if isinstance(target, str):
            res = target
            for token, raw_val in token_vault.items():
                if token in res:
                    res = res.replace(token, raw_val)
            return res
        elif isinstance(target, dict):
            return {k: cls.rehydrate(v, token_vault) for k, v in target.items()}
        elif isinstance(target, list):
            return [cls.rehydrate(i, token_vault) for i in target]
        return target
