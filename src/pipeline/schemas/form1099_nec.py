from typing import Optional, List
from pydantic import BaseModel, Field, model_validator

class Form1099NECSchema(BaseModel):
    tax_year: int = Field(default=2025)
    payer_tin: str
    payer_name: Optional[str] = None
    recipient_tin: str
    recipient_name: Optional[str] = None
    
    box1_nonemployee_compensation: float
    box4_federal_tax_withheld: float = 0.0
    box5_state_tax_withheld: float = 0.0
    state: Optional[str] = None

    validation_flags: List[str] = []

    @model_validator(mode="after")
    def validate_1099_rules(self) -> "Form1099NECSchema":
        flags = []
        if self.box1_nonemployee_compensation <= 0:
            flags.append("Box 1 Nonemployee compensation should be positive.")
        
        if self.box4_federal_tax_withheld > self.box1_nonemployee_compensation:
            flags.append("Box 4 Federal withholding exceeds total compensation.")
            
        self.validation_flags = flags
        return self
