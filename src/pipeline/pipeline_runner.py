from typing import Dict, Any, Optional
from pydantic import BaseModel
from src.pipeline.redaction import LayoutAwarePIIRedactor, PIIMaskResult
from src.pipeline.schemas.w2 import FormW2Schema
from src.pipeline.schemas.form1099_nec import Form1099NECSchema
from src.pipeline.schemas.bank_statement import BankStatementSchema
from src.pipeline.schemas.gst_invoice import GSTInvoiceSchema

class PipelineProcessingResult(BaseModel):
    doc_type: str
    redacted_text: str
    token_vault: Dict[str, str]
    parsed_model: Dict[str, Any]
    rehydrated_model: Dict[str, Any]
    validation_flags: list[str]
    is_valid: bool

class UnifiedExtractionPipeline:
    """
    Executes Document Extraction & Redaction pipeline across US and India packs.
    """

    SCHEMA_MAP = {
        "W-2": FormW2Schema,
        "1099-NEC": Form1099NECSchema,
        "BANK_STATEMENT": BankStatementSchema,
        "GST_INVOICE": GSTInvoiceSchema
    }

    @classmethod
    def process(
        cls,
        doc_type: str,
        raw_text: str,
        raw_extracted_fields: Dict[str, Any],
        bounding_boxes: Optional[list] = None
    ) -> PipelineProcessingResult:
        if doc_type not in cls.SCHEMA_MAP:
            raise ValueError(f"Unsupported doc_type: {doc_type}. Supported: {list(cls.SCHEMA_MAP.keys())}")

        # 1. Layout-Aware PII Masking
        mask_result: PIIMaskResult = LayoutAwarePIIRedactor.redact(raw_text, bounding_boxes)

        # 2. Schema Instantiation and Deterministic Rule Evaluation
        schema_cls = cls.SCHEMA_MAP[doc_type]
        parsed_instance = schema_cls(**raw_extracted_fields)
        flags = getattr(parsed_instance, "validation_flags", [])

        # 3. Secure Rehydration for Authorized Verification
        parsed_dict = parsed_instance.model_dump()
        rehydrated_dict = LayoutAwarePIIRedactor.rehydrate(parsed_dict, mask_result.token_vault)

        return PipelineProcessingResult(
            doc_type=doc_type,
            redacted_text=mask_result.redacted_text,
            token_vault=mask_result.token_vault,
            parsed_model=parsed_dict,
            rehydrated_model=rehydrated_dict,
            validation_flags=flags,
            is_valid=(len(flags) == 0)
        )
