from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "JanConnect"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "dev-only-insecure-change-me-please-use-32plus-bytes"
    allowed_hosts: str = "localhost,127.0.0.1"

    database_url: str = (
        "postgresql+psycopg://janconnect:janconnect_dev_password@localhost:5432/janconnect"
    )
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin_dev_only"
    s3_bucket_raw: str = "janconnect-raw-bronze"
    s3_bucket_media: str = "janconnect-citizen-media"
    s3_region: str = "ap-south-1"

    jandata_user_agent: str = "JanConnect-JanData/0.1 (+https://janconnect.local/about)"
    jandata_default_timeout_seconds: int = 20
    jandata_default_rate_limit_rps: float = 0.5
    jandata_max_retries: int = 3
    jandata_dry_run: bool = False
    jandata_allowed_domains: str = (
        "prayagraj.nic.in,cdn.s3waas.gov.in,lgdirectory.gov.in,"
        "www.myscheme.gov.in,api.data.gov.in,www.pdaprayagraj.org,"
        "www.prayagrajmc.up.gov.in,panchayat.gov.in"
    )

    ogd_data_gov_api_key: str = ""
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""

    feature_ads_enabled: bool = False
    feature_ai_assistant_enabled: bool = False
    feature_google_oauth_enabled: bool = False

    default_district_config: str = "configs/districts/prayagraj.yaml"

    @property
    def allowed_domains_list(self) -> List[str]:
        return [d.strip().lower() for d in self.jandata_allowed_domains.split(",") if d.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
