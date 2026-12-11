from typing import Optional
from sqlalchemy import String, Numeric, Integer, ForeignKey, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import BaseModel
from src.core.vault import PIIVault


class Document(BaseModel):
    __tablename__ = "documents"

    client_id: Mapped[str] = mapped_column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    canonical_filing_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(100), default="application/pdf")
    doc_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # 'W-2', '1099-NEC', 'BANK_STATEMENT', 'GST_INVOICE'
    confidence_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 4), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="RECEIVED")  # 'RECEIVED', 'PROCESSING', 'PENDING_REVIEW', 'APPROVED', 'REJECTED'


class DocumentExtraction(BaseModel):
    __tablename__ = "document_extractions"

    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    extracted_value: Mapped[str] = mapped_column(String(512), nullable=False)  # Masked value if sensitive, raw if non-PII
    encrypted_raw_value: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)  # Encrypted at rest via PIIVault
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    bounding_box: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(50), default="PASSED")  # 'PASSED', 'FLAGGED', 'OVERRIDDEN'
    validation_notes: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    @property
    def raw_unredacted_value(self) -> Optional[str]:
        """Decrypts on demand from the encrypted column for authorized access."""
        if not self.encrypted_raw_value:
            return self.extracted_value
        return PIIVault.decrypt(self.encrypted_raw_value)

    @raw_unredacted_value.setter
    def raw_unredacted_value(self, plaintext: Optional[str]) -> None:
        if plaintext is None:
            self.encrypted_raw_value = None
        else:
            self.encrypted_raw_value = PIIVault.encrypt(str(plaintext))
