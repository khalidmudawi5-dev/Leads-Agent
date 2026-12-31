"""Configuration.

Two layers:

* :class:`EnvSettings` – bootstrap values from ``.env`` (host, port, paths, first-run defaults).
* :class:`AppSettings` – user-editable settings persisted in SQLite (``settings`` table).
  Values missing from the DB fall back to ``.env`` defaults.

Secrets (Google/Odoo passwords) are never stored here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class EnvSettings(BaseSettings):
    """Values read from ``.env`` (UTF-8, BOM tolerated for Windows Notepad)."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8-sig", extra="ignore"
    )

    app_host: str = "127.0.0.1"
    app_port: int = 8765
    agent_owner: str = "خالد"
    odoo_base_url: str = "https://worldofss.odoo.com"
    google_spreadsheet_id: str = ""
    google_sheet_name: str = ""
    google_auth_mode: Literal["oauth", "service_account"] = "oauth"
    dry_run: bool = True
    browser_headless: bool = False
    browser_channel: str = "chromium"
    browser_executable_path: str = ""
    log_level: str = "INFO"
    data_dir: str = ""
    logs_dir: str = ""
    open_browser_on_start: bool = True
    # Open the agent from your phone/other devices over Tailscale (see README_AR). Off by default.
    remote_access: bool = False
    access_pin: str = ""
    # A public https link from anywhere through Tailscale Funnel (https://<pc>.<tailnet>.ts.net).
    # Works only while a sign-in password is set (Settings › الأمان); see README_AR, section 12.1.
    public_link: bool = False
    # Development only: use in-memory Google sheet + fake Odoo adapter.
    use_mocks: bool = False

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir) if self.data_dir else PROJECT_ROOT / "data"

    @property
    def logs_path(self) -> Path:
        return Path(self.logs_dir) if self.logs_dir else PROJECT_ROOT / "logs"

    @property
    def credentials_path(self) -> Path:
        return self.data_path / "credentials"

    @property
    def db_path(self) -> Path:
        return self.data_path / "agent.db"


DEFAULT_COLUMN_MAPPING: dict[str, str] = {
    "company_name": "اسم المنشأة",
    "phone": "رقم الجوال",
    "owner": "المسؤول الحالي",
    "followup_status": "حالة المتابعة",
    "source": "مصدر العميل",
    "trial_registered": "هل تم التسجيل بالنسخة التجريبية",
    "not_subscribed_reason": "سبب عدم الاشتراك",
    "subscription_expiry": "تاريخ انتهاء الاشتراك",
    "notes": "الملاحظات",
    "lead_date": "",
}
REQUIRED_COLUMNS = ("company_name", "phone", "owner", "followup_status")
COLUMN_LABELS_AR: dict[str, str] = {
    "company_name": "اسم المنشأة",
    "phone": "رقم الجوال",
    "owner": "المسؤول الحالي",
    "followup_status": "حالة المتابعة",
    "source": "مصدر العميل",
    "trial_registered": "التسجيل بالنسخة التجريبية",
    "not_subscribed_reason": "سبب عدم الاشتراك",
    "subscription_expiry": "تاريخ انتهاء الاشتراك",
    "notes": "الملاحظات",
    "lead_date": "تاريخ العميل (اختياري للترتيب)",
}

EMPTY_TOKEN = "(فارغ)"

# Before 1.7 the note carried an agent header, the source and a "KLA-…" reference line.
LEGACY_NOTE_TEMPLATE = (
    "متابعة آلية بواسطة Khalid Leads Agent\n"
    "نتيجة التواصل: {result}\n"
    "الملاحظات: {notes}\n"
    "التاريخ: {date}\n"
    "المصدر: {source}\n"
    "المرجع: {ref}"
)
DEFAULT_NOTE_TEMPLATE = (
    "نتيجة التواصل: {result}\n"
    "الملاحظات: {notes}\n"
    "التاريخ: {date}"
)


DEFAULT_QUICK_NOTES = [
    "طلب عرض سعر", "مهتم بنظام رصد التواجد", "أرسلنا العرض بالإيميل", "يحتاج موافقة الإدارة",
    "مشغول، يتصل لاحقًا", "الرقم مغلق", "طلب التواصل عبر واتساب", "لديه نظام آخر حاليًا",
]

DEFAULT_WHATSAPP_TEMPLATES: list[dict[str, str]] = [
    {"name": "لم يتم الرد", "text": "السلام عليكم ورحمة الله،\nمعك {owner}. حاولت أتواصل معكم بخصوص طلب {company}، متى يناسبكم نتواصل؟"},
    {"name": "متابعة", "text": "السلام عليكم ورحمة الله،\nمعك {owner}، أتابع معكم بخصوص طلب {company}. هل عندكم أي استفسار؟"},
    {"name": "النسخة التجريبية", "text": "السلام عليكم ورحمة الله،\nمعك {owner}. هذا رابط النسخة التجريبية لـ {company}:\n\nبانتظار ملاحظاتكم."},
]


class AppSettings(BaseModel):
    """User-editable settings (Settings screen / setup wizard)."""

    # General
    agent_owner: str = "خالد"
    setup_completed: bool = False
    # Google
    google_auth_mode: Literal["oauth", "service_account"] = "oauth"
    spreadsheet_id: str = ""
    sheet_name: str = ""
    header_row: int = Field(default=1, ge=1, le=50)
    column_mapping: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_COLUMN_MAPPING))
    pending_status_values: list[str] = Field(default_factory=lambda: ["", "لم يتم الرد", "متابعة"])
    append_notes: bool = True
    # Keep the owner's rows at the sheet's normal height after a write (Google enlarges a row when a
    # wrapped note is written); 0 = the most common row height of the tab.
    sheet_keep_row_height: bool = True
    sheet_row_height_px: int = Field(default=0, ge=0, le=400)
    # Optional prefix of each sheet note, e.g. "[{date} - {owner}]"; empty = the note only (no name/time).
    note_stamp_format: str = ""
    # Each sheet note on one line; several notes in the cell are separated by " | ".
    sheet_note_single_line: bool = True
    validate_dropdown_values: bool = True
    # Odoo
    odoo_base_url: str = "https://worldofss.odoo.com"
    odoo_crm_url: str = ""
    odoo_lead_url_template: str = "{base}/odoo/crm.lead/{id}"
    odoo_note_template: str = DEFAULT_NOTE_TEMPLATE
    odoo_write_method: Literal["ui_first", "rpc_first"] = "ui_first"
    odoo_activity_type_xmlid: str = "mail.mail_activity_data_todo"
    # Customers missing from Odoo are added from the agent as a Lead (CRM > Leads, like the other
    # customers) or as an Opportunity (CRM > Pipeline).
    odoo_new_record_type: Literal["lead", "opportunity"] = "lead"
    # Technical name of the lead's «UTM Source» field; empty = detect it (a field labelled
    # "UTM Source", e.g. x_studio_utm_source, otherwise Odoo's standard source_id).
    odoo_utm_source_field: str = ""
    # fast: hand the Odoo number straight to Windows/Phone Link (instant, no browser);
    # odoo_click: open the lead and click Odoo's own Call link; windows_handler: read that link, then Windows.
    call_launch_mode: Literal["fast", "odoo_click", "windows_handler"] = "fast"
    # Block calling a number that fails the phone check (the user can still choose "call anyway").
    call_check_phone: bool = True
    call_fallback_windows_handler: bool = False
    # Automation
    auto_load_next: bool = True
    auto_sync_source: bool = True
    # Write the sheet's «مصدر العميل» as soon as the lead is matched (from its Odoo UTM Source via
    # Source Mapping), not only when a call result is saved. Dry Run writes nothing.
    auto_write_source: bool = True
    auto_open_odoo_lead: bool = True
    next_lead_delay_seconds: int = Field(default=3, ge=0, le=60)
    dry_run: bool = True
    lead_ordering: Literal["sheet_order", "sheet_reverse", "oldest_first", "newest_first"] = "sheet_order"
    duplicate_window_seconds: int = Field(default=60, ge=0, le=3600)
    # Live sync: poll the open lead in Odoo and refresh the agent when anything changes there.
    live_sync_enabled: bool = True
    live_sync_interval_seconds: int = Field(default=5, ge=2, le=120)
    chatter_history_limit: int = Field(default=40, ge=5, le=200)
    # WhatsApp: message templates ({company} {owner} {contact} {date}) and logging the message.
    whatsapp_templates: list[dict[str, str]] = Field(default_factory=lambda: [dict(t) for t in DEFAULT_WHATSAPP_TEMPLATES])
    whatsapp_log: bool = True
    # After a WhatsApp message from the queue, move on: the customer is skipped for today (see «المتخطَّون»).
    whatsapp_auto_next: bool = True
    # Leave out of the queue customers who already got a WhatsApp from the agent in the last N days
    # (0 = off, 1 = today). Lets a campaign be sent over several days without messaging anyone twice.
    whatsapp_hide_days: int = Field(default=0, ge=0, le=90)
    # Where you stopped, per status filter: {filter key: {"last": {...}, "pin": {...}}}.
    queue_bookmarks: dict[str, dict] = Field(default_factory=dict)
    # Quotation (same calculation and PDF design as DS «عرض السعر»). The company block of the PDF
    # (CR, VAT number, bank, terms…) starts from DS's defaults (ds/settings_store.py) and is editable in Settings.
    quote_product: str = "رصد التواجد"
    quote_default_package: str = "الباقة المخصصة"
    quote_default_price: float = Field(default=100, ge=0)
    quote_vat_rate: float = Field(default=15, ge=0, le=100)
    quote_prices_include_vat: bool = True
    quote_validity_days: int = Field(default=30, ge=1, le=365)
    quote_company_name: str = "شركة عالم النظم والبرامج"
    quote_cr: str = "1010248228"
    quote_vat_number: str = "301061787100003"
    quote_address: str = "Riyadh - Al Qasim"
    quote_phone: str = "+966 92 000 8656"
    quote_email: str = "info@worldofss.com"
    quote_website: str = "www.worldofss.com"
    quote_bank_name: str = "مصرف الراجحي"
    quote_bank_account_name: str = "شركة عالم النظم والبرامج"
    quote_bank_account_no: str = "599000010006084544776"
    quote_bank_iban: str = "SA6780000599608014544776"
    quote_terms: str = "في حال سداد مبلغ الاشتراك يمكنكم إرسال إيصال الدفع عبر وسائل التواصل المعتمدة.\nالأسعار لا تشمل أي تكاليف مرتبطة بالتكامل مع الأنظمة الخارجية، حيث يتم احتسابها بشكل مستقل ومنفصل."
    # Follow-ups: due ones first in the queue; future ones wait until their date.
    followups_first: bool = True
    hide_future_followups: bool = True
    # Remind N minutes before a follow-up that has a time (0 = off), with a soft sound.
    followup_reminder_minutes: int = Field(default=30, ge=0, le=240)
    followup_reminder_sound: bool = True
    # Move the Odoo lead to a stage when a result is saved: {result code: Odoo stage name} (empty = off).
    # A lead is never moved back to an earlier stage (unless turned off) and never out of a Won stage.
    odoo_stage_by_result: dict[str, str] = Field(default_factory=dict)
    odoo_stage_no_back: bool = True
    # No answer: back in the queue after N hours (0 = off: stays done for the session); after M attempts
    # suggest WhatsApp / invalid number (0 = never).
    no_answer_retry_hours: int = Field(default=4, ge=0, le=168)
    no_answer_max_attempts: int = Field(default=3, ge=0, le=20)
    # Count earlier attempts from the sheet's notes cell (entries with these words = no answer).
    sheet_history_enabled: bool = True
    no_answer_keywords: list[str] = Field(default_factory=lambda: [
        "لم يتم الرد", "لم يرد", "لا يرد", "ما رد", "مارد", "ماترد", "لا يوجد رد", "بدون رد", "مغلق", "مقفل",
        "خارج التغطية", "خارج الخدمة", "no answer"])
    # Daily goal (results recorded today); 0 = hidden.
    daily_call_goal: int = Field(default=40, ge=0, le=1000)
    # Check the sheet for new customers every N minutes while the dashboard is open (0 = off).
    sheet_poll_minutes: int = Field(default=5, ge=0, le=120)
    # One-click phrases under the result note.
    quick_notes: list[str] = Field(default_factory=lambda: list(DEFAULT_QUICK_NOTES))
    # End-of-day summary shown automatically at this local time ("" = only on demand).
    day_summary_time: str = "17:00"
    # Advanced
    browser_profile_path: str = ""
    browser_channel: str = "chromium"
    browser_executable_path: str = ""
    browser_headless: bool = False
    navigation_timeout_ms: int = Field(default=30000, ge=3000, le=180000)
    action_timeout_ms: int = Field(default=10000, ge=1000, le=120000)
    retry_attempts: int = Field(default=2, ge=1, le=5)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("day_summary_time")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            return ""
        try:
            h, m = (int(x) for x in v.split(":"))
        except ValueError as exc:
            raise ValueError("الوقت بصيغة HH:MM") from exc
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError("الوقت بصيغة HH:MM")
        return f"{h:02d}:{m:02d}"

    @field_validator("quick_notes")
    @classmethod
    def _notes(cls, v: list[str]) -> list[str]:
        return [x.strip()[:120] for x in v if x and x.strip()][:30]

    @field_validator("odoo_base_url")
    @classmethod
    def _strip_url(cls, v: str) -> str:
        return v.strip().rstrip("/")

    @property
    def crm_url(self) -> str:
        return self.odoo_crm_url.strip() or f"{self.odoo_base_url}/odoo/crm"

    def lead_url(self, lead_id: int) -> str:
        return self.odoo_lead_url_template.format(base=self.odoo_base_url, id=lead_id)

    def filter_key(self) -> str:
        """Stable key of the selected statuses (bookmarks are kept per filter)."""
        return "|".join(sorted(self.pending_values_normalized())) or "-"

    def pending_values_normalized(self) -> set[str]:
        from app.utils.text import normalize_text

        return {"" if v.strip() == EMPTY_TOKEN else normalize_text(v) for v in self.pending_status_values}

    def missing_basics(self) -> list[str]:
        """Human (Arabic) list of what is still missing for the dashboard to work."""
        missing: list[str] = []
        if not self.agent_owner.strip():
            missing.append("اسم المستخدم")
        if not self.spreadsheet_id.strip():
            missing.append("Spreadsheet ID")
        if not self.sheet_name.strip():
            missing.append("اسم الـTab")
        for key in REQUIRED_COLUMNS:
            if not self.column_mapping.get(key, "").strip():
                missing.append(f"ربط عمود {COLUMN_LABELS_AR[key]}")
        if not self.odoo_base_url:
            missing.append("رابط Odoo")
        return missing


def defaults_from_env(env: EnvSettings) -> AppSettings:
    """First-run defaults: AppSettings seeded from .env values."""
    return AppSettings(
        agent_owner=env.agent_owner,
        google_auth_mode=env.google_auth_mode,
        spreadsheet_id=env.google_spreadsheet_id,
        sheet_name=env.google_sheet_name,
        odoo_base_url=env.odoo_base_url,
        dry_run=env.dry_run,
        browser_headless=env.browser_headless,
        browser_channel=env.browser_channel,
        browser_executable_path=env.browser_executable_path,
        log_level=env.log_level.upper() if env.log_level.upper() in {"DEBUG", "INFO", "WARNING", "ERROR"} else "INFO",
    )
