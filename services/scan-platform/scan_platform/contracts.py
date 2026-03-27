from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SyncDomScanRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    source_url: str = Field(alias="source_url")
    html: str | None = None
    html_gzip_base64: str | None = Field(default=None, alias="html_gzip_base64")
    html_encoding: str = Field(default="identity", alias="html_encoding")
    page_context: dict[str, Any] | None = Field(default=None, alias="page_context")
    debug: bool = False

    @model_validator(mode="after")
    def validate_payload(self) -> "SyncDomScanRequest":
        if not (self.html and self.html.strip()) and not (self.html_gzip_base64 and self.html_gzip_base64.strip()):
            raise ValueError("Provide html or html_gzip_base64.")
        return self


class SyncDomFeatureScanRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    source_url: str = Field(alias="source_url")
    node_feature: list[list[float]] | None = Field(default=None, alias="node_feature")
    edge_index: list[list[int]] | None = Field(default=None, alias="edge_index")
    domain: list[list[float]] | None = None
    len_domain: int | None = Field(default=None, alias="len_domain")
    page_context: dict[str, Any] | None = Field(default=None, alias="page_context")
    debug: bool = False

    @model_validator(mode="after")
    def validate_payload(self) -> "SyncDomFeatureScanRequest":
        feature_fields = [self.node_feature, self.edge_index, self.domain, self.len_domain]
        provided_count = sum(value is not None for value in feature_fields)
        if provided_count not in {0, 4}:
            raise ValueError("Provide all of node_feature, edge_index, domain, and len_domain together.")
        return self


class PresignUploadRequest(BaseModel):
    filename: str = "screenshot.png"
    content_type: str = "image/png"


class EmailLink(BaseModel):
    text: str | None = None
    href: str


class FullScanJobRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    source_url: str = Field(alias="source_url")
    html: str | None = None
    html_gzip_base64: str | None = Field(default=None, alias="html_gzip_base64")
    html_encoding: str = Field(default="identity", alias="html_encoding")
    page_context: dict[str, Any] | None = Field(default=None, alias="page_context")
    screenshot_s3_key: str = Field(alias="screenshot_s3_key")
    screenshot_content_type: str = Field(default="image/jpeg", alias="screenshot_content_type")
    screenshot_width: int | None = Field(default=None, alias="screenshot_width")
    screenshot_height: int | None = Field(default=None, alias="screenshot_height")
    screenshot_scale: float | None = Field(default=None, alias="screenshot_scale")
    screenshot_capture_mode: str | None = Field(default=None, alias="screenshot_capture_mode")

    @model_validator(mode="after")
    def validate_payload(self) -> "FullScanJobRequest":
        if not self.screenshot_s3_key.strip():
            raise ValueError("screenshot_s3_key is required.")
        if not (self.html and self.html.strip()) and not (self.html_gzip_base64 and self.html_gzip_base64.strip()):
            raise ValueError("Provide html or html_gzip_base64.")
        return self


class UrlScanJobRequest(BaseModel):
    url: str


class EmailCheckJobRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    provider: str = "gmail"
    page_url: str = Field(alias="page_url")
    sender_name: str = Field(default="", alias="sender_name")
    sender_email: str = Field(default="", alias="sender_email")
    subject: str = ""
    body_text: str = Field(default="", alias="body_text")
    links: list[EmailLink] = Field(default_factory=list)
    attachments: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    page_context: dict[str, Any] | None = Field(default=None, alias="page_context")
    screenshot_s3_key: str | None = Field(default=None, alias="screenshot_s3_key")
    screenshot_content_type: str | None = Field(default=None, alias="screenshot_content_type")
    screenshot_width: int | None = Field(default=None, alias="screenshot_width")
    screenshot_height: int | None = Field(default=None, alias="screenshot_height")
    screenshot_scale: float | None = Field(default=None, alias="screenshot_scale")
    screenshot_capture_mode: str | None = Field(default=None, alias="screenshot_capture_mode")

    @model_validator(mode="after")
    def validate_payload(self) -> "EmailCheckJobRequest":
        if not self.page_url.strip():
            raise ValueError("page_url is required.")
        if not self.subject.strip() and not self.body_text.strip():
            raise ValueError("Provide subject or body_text.")
        return self


class FeedbackSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    kind: str
    url: str
    source: str = "extension"
    source_url: str | None = Field(default=None, alias="source_url")
    html: str | None = None
    html_gzip_base64: str | None = Field(default=None, alias="html_gzip_base64")
    html_encoding: str = Field(default="identity", alias="html_encoding")
    page_context: dict[str, Any] | None = Field(default=None, alias="page_context")
    summary: dict[str, Any] | str | None = None
    notes: list[str] = Field(default_factory=list)


class CreateJobResponse(BaseModel):
    job_id: str
    status: str


class JobStatusResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    requested_url: str
    created_at: str
    updated_at: str
    result: dict[str, Any] | None = None
    artifacts: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


class FeedbackListResponse(BaseModel):
    items: list[dict[str, Any]]
