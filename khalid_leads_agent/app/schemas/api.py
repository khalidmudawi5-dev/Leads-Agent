"""Request bodies for the JSON API."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ResultIn(BaseModel):
    """A call result coming from the result panel.

    ``input_channel`` is "form" in V1. V2 TODO: a "voice" channel will fill the
    same model (see ``call_result_service`` module docstring).
    """

    idempotency_key: str = Field(min_length=8, max_length=80)
    fingerprint: str | None = None
    odoo_lead_id: int | None = None
    result_code: str = Field(min_length=1, max_length=120)  # a code (INTERESTED…) or "S:<sheet dropdown value>"
    note: str = ""
    source_value: str = ""
    save_source_mapping: bool = False
    source_odoo_value: str = ""
    not_subscribed_reason: str = ""
    trial_registered: str = ""  # value for «هل تم التسجيل بالنسخة التجريبية» ("" = no change)
    subscription_expiry: str = ""
    followup_date: str = ""
    followup_time: str = ""
    followup_note: str = ""
    # «متابعة لاحقًا» as an action next to any result: Odoo Activity + the agent's follow-up list.
    schedule_followup: bool = False
    update_sheet: bool = True
    add_odoo_note: bool = True
    update_stage: bool = True  # move the Odoo lead to the stage mapped to this result (if any)
    call_started_at: datetime | None = None
    call_ended_at: datetime | None = None
    input_channel: Literal["form", "voice"] = "form"
    preview_only: bool = False
    manual_company: str = ""
    manual_phone: str = ""


class SkipIn(BaseModel):
    mode: Literal["10m", "30m", "today", "session"] = "session"
    reason: str = ""


class SessionStartIn(BaseModel):
    resume: bool = True


class SearchIn(BaseModel):
    query: str = ""


class WhatsAppIn(BaseModel):
    tel: str = Field(default="", max_length=40)
    text: str = Field(default="", max_length=4000)
    template: str = Field(default="", max_length=100)
    log: bool | None = None  # None = the «whatsapp_log» setting
    next: bool | None = None  # None = the «whatsapp_auto_next» setting
    file: str = Field(default="", max_length=64)  # attachment id from the template ("" = none)
    file_name: str = Field(default="", max_length=120)
    agent_copy: bool = True  # False: the page already copied the picture itself


class CreateLeadIn(BaseModel):
    company: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=40)
    contact_name: str = Field(default="", max_length=120)
    source: str | None = Field(default=None, max_length=200)  # sheet source value; None = the sheet's own
    force: bool = False


class SelectCandidateIn(BaseModel):
    odoo_id: int | None = None
    ui_index: int | None = None
    ui_query: str = ""


class LinkOdooIn(BaseModel):
    odoo_id: int | None = None
    ui_index: int | None = None
    ui_query: str = Field(default="", max_length=200)
    add_phone: bool = True


class ManualOpenIn(BaseModel):
    odoo_id: int


class SourceMappingIn(BaseModel):
    odoo_value: str
    sheet_value: str


class StatusMappingItem(BaseModel):
    code: str
    label: str = ""
    sheet_value: str = ""
    sort_order: int = 0


class StatusMappingIn(BaseModel):
    items: list[StatusMappingItem]


class PinIn(BaseModel):
    note: str = Field(default="", max_length=200)


class StatusFilterIn(BaseModel):
    """Follow-up statuses the queue should look for ("" = empty cell)."""

    values: list[str] = Field(default_factory=list, max_length=100)


class CallIn(BaseModel):
    """Which number to call (auto | phone | mobile | sheet) and whether to skip the phone check."""

    target: Literal["auto", "phone", "mobile", "sheet"] = "auto"
    force: bool = False
    odoo_id: int | None = None
    # The page dials the returned tel: itself (agent opened from a phone): nothing is launched on the PC.
    client_dial: bool = False


class QuoteIn(BaseModel):
    """Quotation fields (same as the DS «عرض السعر» form)."""

    company_name: str = Field(default="", max_length=200)
    contact_name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=200)
    mobile: str = Field(default="", max_length=40)
    package_name: str = Field(default="الباقة المخصصة", max_length=100)
    face: bool = False
    voice: bool = False
    employee_count: int = Field(default=1, ge=1, le=1_000_000)
    users_count: int = Field(default=0, ge=0, le=1_000_000)
    billing_cycle: Literal["annual", "monthly"] = "annual"
    period_count: int = Field(default=1, ge=1, le=120)
    bonus_months: int = Field(default=0, ge=0, le=60)
    price_per_employee: float = Field(default=100, ge=0)
    vat_rate: float = Field(default=15, ge=0, le=100)
    prices_include_vat: bool = True
    total_mode: Literal["auto", "manual"] = "auto"
    total: float | None = Field(default=None, ge=0)
    valid_until: date | None = None
    notes: str = Field(default="", max_length=2000)


class QuoteSendIn(QuoteIn):
    channel: Literal["whatsapp", "email"]
    tel: str = Field(default="", max_length=40)
    email_to: str = Field(default="", max_length=400)
    subject: str = Field(default="", max_length=300)
    message: str = Field(default="", max_length=4000)
    idempotency_key: str = Field(min_length=8, max_length=80)
    manual_phone: str = Field(default="", max_length=40)  # Odoo-search customer: number kept in the history


class QuoteManualIn(BaseModel):
    """A customer opened from the Odoo search (no sheet row): what the card already shows."""
    odoo_id: int
    company_name: str = Field(default="", max_length=300)
    contact_name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=60)
    mobile: str = Field(default="", max_length=60)
