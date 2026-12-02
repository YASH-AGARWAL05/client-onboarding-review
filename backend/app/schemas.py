from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    workspace_id: str

    model_config = ConfigDict(from_attributes=True)


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str


class ApplicationFields(BaseModel):
    company_name: str = Field(default="", max_length=200)
    registration_number: str = Field(default="", max_length=80)
    contact_name: str = Field(default="", max_length=160)
    contact_email: str = Field(default="", max_length=254)
    requested_service: str = Field(default="", max_length=160)
    service_description: str = Field(default="", max_length=2000)


class ApplicationCreate(ApplicationFields):
    pass


class ApplicationUpdate(ApplicationFields):
    company_name: str = Field(max_length=200)
    registration_number: str = Field(max_length=80)
    contact_name: str = Field(max_length=160)
    contact_email: str = Field(max_length=254)
    requested_service: str = Field(max_length=160)
    service_description: str = Field(max_length=2000)
    expected_version: int = Field(ge=1)


class TransitionIn(BaseModel):
    expected_version: int = Field(ge=1)


class RequestChangesIn(TransitionIn):
    reason: str = Field(min_length=1, max_length=2000)


class ApplicationOut(ApplicationFields):
    id: str
    workspace_id: str
    client_id: str
    status: str
    version: int
    demo_case: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationPage(BaseModel):
    items: list[ApplicationOut]
    total: int
    limit: int
    offset: int


class ValidationOut(BaseModel):
    can_submit: bool
    can_approve: bool
    blockers: list[str]
    submit_blockers: list[str] = []
    approval_blockers: list[str] = []


class FlagResolutionIn(BaseModel):
    expected_version: int = Field(ge=1)
    status: str
    reason: str = Field(min_length=1, max_length=2000)


class CorrectionIn(BaseModel):
    expected_version: int = Field(ge=1)
    document_id: str
    field_name: str = Field(min_length=1, max_length=50)
    corrected_value: str = Field(min_length=1, max_length=500)
    reason: str = Field(min_length=1, max_length=2000)
