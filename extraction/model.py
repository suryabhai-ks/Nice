from typing import Optional, List, Dict
from pydantic import BaseModel, Field, validator

class VietnamAddress(BaseModel):
    """Structured model for Vietnamese address components"""

    unit: Optional[str] = Field(
        None,
        description="Unit or apartment number (e.g., P.101, Căn 205, Phòng 12A)"
    )
    floor: Optional[str] = Field(
        None,
        description="Floor or level number (e.g., 3F, Tầng 12, 18/F, Lầu 5)"
    )
    building: Optional[str] = Field(
        None,
        description="Building or tower name (e.g., Vincom Center, Landmark 81)"
    )
    street_number: Optional[str] = Field(
        None,
        description="Street or house number (e.g., 25A, 123, 45/7)"
    )
    street_name: Optional[str] = Field(
        None,
        description="Street name (e.g., Nguyen Trai, Le Loi, Pham Ngoc Thach)"
    )
    ward_or_district: Optional[str] = Field(
        None,
        description="Ward or District name (e.g., Phường Ben Nghe, Quận 1, Phường Trung Văn)"
    )
    searched_fields: Optional[List[str]] = Field(
        None,
        description="List of fields that were enhanced using search (deprecated - always null)"
    )
    confidence_level: Optional[str] = Field(
        None,
        description="Confidence level of extraction: High, Mid, or Low"
    )
    city_name: Optional[str] = Field(
        None,
        description="Comma-separated location names (e.g., 'Hà Nội, Quận 1, Phường Ben Nghe')"
    )
    abbreviation: Optional[str] = Field(
        None,
        description="Comma-separated abbreviations (e.g., 'HN, Q, P.Ben Nghe')"
    )

    @validator('confidence_level')
    def validate_confidence(cls, v):
        if v is not None:
            allowed = {'High', 'Mid', 'Low'}
            if v not in allowed:
                raise ValueError(f'confidence_level must be one of {allowed}')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "unit": "P.101",
                "floor": "Tầng 12",
                "building": "Vincom Center",
                "street_number": "25A",
                "street_name": "Nguyen Trai",
                "ward_or_district": "Phường Ben Nghe, Quận 1",
                "searched_fields": None,
                "confidence_level": "High"
            }
        }

class VietnamAddressList(BaseModel):
    addresses: List[VietnamAddress] = Field(
        ...,
        description="List of structured Vietnamese address components"
    )