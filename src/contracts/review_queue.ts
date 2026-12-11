/**
 * TypeScript API Contract for the Accounting AI Review Queue
 * Version: 1.0.0
 * Jurisdiction Support: US & India Packs
 */

export type DocumentType = 
  | 'W-2' 
  | '1099-NEC' 
  | '1099-MISC' 
  | '1040' 
  | '1120-S' 
  | 'BANK_STATEMENT' 
  | 'GST_INVOICE' 
  | 'TDS_CERTIFICATE';

export type ReviewStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'OVERRIDDEN';

export type ValidationStatus = 'PASSED' | 'FLAGGED' | 'OVERRIDDEN';

export type UserRole = 'PARTNER' | 'MANAGER' | 'SENIOR' | 'STAFF' | 'BOOKKEEPER';

/**
 * Normalized coordinates on a [0.0, 1.0] scale relative to page width and height.
 */
export interface BoundingBox {
  page: number;
  ymin: number; // Top coordinate (0 = top of page, 1 = bottom)
  xmin: number; // Left coordinate (0 = left margin, 1 = right margin)
  ymax: number; // Bottom coordinate
  xmax: number; // Right coordinate
}

export interface ReviewQueueSummaryItem {
  id: string;
  document_id: string;
  client_id: string;
  client_name: string;
  file_name: string;
  doc_type: DocumentType;
  overall_confidence: number; // 0.00 to 1.00
  status: ReviewStatus;
  reason: string;
  flagged_fields_count: number;
  created_at: string;
  deadline?: string;
  assigned_to?: string;
}

export interface FieldExtractionDto {
  id: string;
  field_name: string;
  label: string; // e.g. "Box 1: Wages, Tips, Other Comp"
  category: 'IDENTIFIER' | 'FINANCIAL' | 'DATE' | 'METADATA';
  extracted_value: string; // Display token or unredacted based on permissions
  raw_unredacted_value?: string; // Only populated if reviewer has IRC §7216 / staff permission
  confidence: number;
  page_number: number;
  bounding_box: BoundingBox;
  validation_status: ValidationStatus;
  validation_notes?: string;
  is_editable: boolean;
}

export interface ReviewDetailResponse {
  review_id: string;
  workflow_id: string;
  status: ReviewStatus;
  reason: string;
  
  client: {
    id: string;
    name: string;
    entity_type: string;
    has_active_7216_consent: boolean;
  };

  document: {
    id: string;
    file_name: string;
    storage_url: string; // Signed preview URL for PDF/Image viewer
    doc_type: DocumentType;
    total_pages: number;
    uploaded_at: string;
  };

  validation_summary: {
    total_fields: number;
    passed_fields: number;
    flagged_fields: number;
    deterministic_checks_passed: boolean;
  };

  extractions: FieldExtractionDto[];
}

export interface FieldOverrideItem {
  field_name: string;
  old_value: string;
  new_value: string;
  reason?: string;
}

export interface ReviewDecisionRequest {
  decision: 'APPROVE' | 'REJECT' | 'OVERRIDE';
  reviewer_id: string;
  reviewer_role: UserRole;
  notes?: string;
  field_overrides?: FieldOverrideItem[];
}

export interface ReviewDecisionResponse {
  review_id: string;
  workflow_status: 'COMPLETED' | 'FAILED' | 'WAITING_HUMAN';
  document_status: 'APPROVED' | 'REJECTED';
  audit_log_id: string;
  timestamp: string;
}
