from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field, field_validator


class DistrictSourceBinding(BaseModel):
    id: str = Field(..., min_length=2, max_length=128)
    adapter: str = Field(..., min_length=2, max_length=128)
    base_url: str
    enabled: bool = False
    rate_limit_rps: float = Field(default=0.5, gt=0.0, le=5.0)
    timeout_seconds: int = Field(default=20, ge=1, le=120)
    max_retries: int = Field(default=3, ge=0, le=10)
    schedule_cron: Optional[str] = None
    config: Optional[dict[str, Any]] = None


class DistrictGeographyConfig(BaseModel):
    confirmed_assembly_codes: list[int] = Field(default_factory=list)
    assembly_reference: Optional[str] = None
    authorized_lgd_csv: Optional[str] = None
    portal_geography_source: Optional[str] = None
    auto_create_communities: bool = True


class DistrictMetadata(BaseModel):
    key: str = Field(..., pattern=r"^[a-z0-9_]+$")
    name: str
    name_hi: Optional[str] = None
    aliases: list[str] = Field(default_factory=list)
    historical_aliases: list[str] = Field(default_factory=list)
    state: str
    country: str = "India"
    lgd_code: Optional[str] = None
    census_2011_code: Optional[str] = None
    enabled: bool = True
    default_language: str = "hi"
    timezone: str = "Asia/Kolkata"

    @field_validator("default_language")
    @classmethod
    def check_lang(cls, v: str) -> str:
        if v not in {"hi", "en"}:
            raise ValueError("default_language must be 'hi' or 'en'")
        return v


class DistrictConfig(BaseModel):
    district: DistrictMetadata
    geography: DistrictGeographyConfig = Field(default_factory=DistrictGeographyConfig)
    sources: list[DistrictSourceBinding] = Field(default_factory=list)


def load_district_config(config_path: str | Path) -> DistrictConfig:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"District config not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return DistrictConfig.model_validate(raw)
