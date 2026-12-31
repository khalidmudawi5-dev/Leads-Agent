"""Quotation («عرض السعر») from the dashboard – same calculation and PDF design as DS.

* ``calculate_totals`` / ``fmt_money`` / ``duration_text`` … are ported unchanged from DS
  ``quote_service.py`` and ``ds/routes/quotes.py`` (``_quote_view``), so a quotation made here gives
  the same numbers as the one made in DS.
* The PDF is DS's own ``quote_pdf.html`` (two A4 pages). The agent renders it as a page with the
  font and logo inlined; the browser's «Save as PDF» produces the file (no Chrome on the server).
* Sending opens the WhatsApp link (``wa_url``) or ``mailto:`` with a ready message (the user presses Send) and records
  the result ``QUOTE_SENT`` through :class:`ResultService` – so Dry Run, the idempotency key and the
  duplicate window apply exactly as for a call result (Odoo Log note + sheet status and notes).
"""
from __future__ import annotations

import base64
import logging
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.adapters.odoo.base import OdooLead
from app.config import AppSettings
from app.db import Database
from app.errors import AgentError
from app.repositories.lead_repo import LeadCacheRepository
from app.schemas.api import QuoteIn, QuoteManualIn, QuoteSendIn, ResultIn
from app.services.call_result_service import ResultService
from app.services.settings_service import SettingsService
from app.services.whatsapp_service import wa_url
from app.utils.phone import check_phone
from app.utils.timeutils import localnow

log = logging.getLogger(__name__)

APP_DIR = Path(__file__).resolve().parents[1]
QUOTE_STATIC_DIR = APP_DIR / "static" / "quote"
RESULT_CODE = "QUOTE_SENT"
BILLING_CYCLES = {"annual": "سنوي", "monthly": "شهري"}
PACKAGES = ["الباقة الشهرية", "الباقة السنوية", "الباقة المخصصة"]
TWO_PLACES = Decimal("0.01")
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
CHANNELS = {"whatsapp": "واتساب", "email": "البريد الإلكتروني"}


# --------------------------------------------------------------- DS calculation (unchanged)
def to_decimal(value, default="0") -> Decimal:
    try:
        text = str(value if value not in (None, "") else default).replace(",", "").replace("٬", "").strip()
        text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789."))
        return Decimal(text)
    except Exception:
        return Decimal(default)


def calculate_totals(employee_count, price_per_employee, billing_cycle, period_count,
                     vat_rate, prices_include_vat, manual_total=None) -> dict[str, Decimal]:
    """Same as DS: employees × periods × price; VAT inside the price or added on top.

    ``manual_total`` is a total incl. VAT typed by hand (VAT and the amount before it come from it).
    """
    employees = Decimal(max(0, int(employee_count or 0)))
    periods = Decimal(max(1, int(period_count or 1)))
    price = to_decimal(price_per_employee)
    rate = to_decimal(vat_rate, "15") / Decimal(100)
    gross = employees * periods * price

    if manual_total is not None:
        total = to_decimal(manual_total)
        subtotal = total / (1 + rate) if rate else total
    elif prices_include_vat:
        total = gross
        subtotal = total / (1 + rate) if rate else total
    else:
        subtotal = gross
        total = subtotal * (1 + rate)

    total = total.quantize(TWO_PLACES, ROUND_HALF_UP)
    subtotal = subtotal.quantize(TWO_PLACES, ROUND_HALF_UP)
    vat = (total - subtotal).quantize(TWO_PLACES, ROUND_HALF_UP)
    return {"gross": gross.quantize(TWO_PLACES, ROUND_HALF_UP), "subtotal": subtotal, "vat": vat, "total": total}


def fmt_money(value) -> str:
    """1400 -> '1,400' and 1400.5 -> '1,400.50'."""
    d = to_decimal(value).quantize(TWO_PLACES, ROUND_HALF_UP)
    if d == d.to_integral_value():
        return f"{int(d):,}"
    return f"{d:,.2f}"


def arabic_date(value: date | None) -> str:
    if not value:
        return "—"
    return f"{value.day} {AR_MONTHS[value.month - 1]} {value.year}"


def duration_text(billing_cycle: str, period_count: int) -> str:
    n = max(1, int(period_count or 1))
    if billing_cycle == "monthly":
        return "شهر واحد" if n == 1 else ("شهران" if n == 2 else f"{n} أشهر" if n <= 10 else f"{n} شهرًا")
    return "سنة واحدة" if n == 1 else ("سنتان" if n == 2 else f"{n} سنوات" if n <= 10 else f"{n} سنة")


def months_text(n: int) -> str:
    n = int(n or 0)
    if n == 1:
        return "شهر واحد"
    if n == 2:
        return "شهران"
    if 3 <= n <= 10:
        return f"{n} أشهر"
    return f"{n} شهرًا"


def compute(q: QuoteIn) -> dict:
    """Server-side numbers (the source of truth). With a manual total the price per employee is
    recalculated from it, as DS does, so the PDF table stays consistent."""
    manual = q.total if q.total_mode == "manual" and q.total is not None else None
    t = calculate_totals(q.employee_count, q.price_per_employee, q.billing_cycle, q.period_count, q.vat_rate,
                         q.prices_include_vat, manual)
    price = to_decimal(q.price_per_employee)
    if manual is not None:
        units = Decimal(q.employee_count * q.period_count) or Decimal(1)
        price = ((t["total"] if q.prices_include_vat else t["subtotal"]) / units).quantize(TWO_PLACES)
    return {**t, "price_per_employee": price}


# --------------------------------------------------------------- PDF view (DS _quote_view)
def quote_view(q: QuoteIn, s: AppSettings, today: date | None = None) -> dict:
    today = today or localnow().date()
    n = compute(q)
    cycle = q.billing_cycle
    include_vat = q.prices_include_vat
    base_months = q.period_count * 12 if cycle == "annual" else q.period_count
    methods = [name for flag, name in ((True, "بصمة الإصبع"), (q.face, "بصمة الوجه"), (q.voice, "بصمة الصوت")) if flag]
    terms = ["جميع المبالغ المذكورة بالريال السعودي " + (
        "وشاملة ضريبة القيمة المضافة." if include_vat
        else "ولا تشمل ضريبة القيمة المضافة، وتُضاف الضريبة كما هو موضح في الملخص.")]
    terms += [line.strip() for line in (s.quote_terms or "").splitlines() if line.strip()]
    return {
        "number": "—",
        "date_text": arabic_date(today),
        "valid_until_text": arabic_date(q.valid_until or today + timedelta(days=s.quote_validity_days)),
        "company_name": q.company_name,
        "contact_name": q.contact_name,
        "prepared_by": s.agent_owner,
        "product": s.quote_product or "رصد التواجد",
        "package_name": q.package_name or "الباقة المخصصة",
        "fingerprint": True, "face": q.face, "voice": q.voice,
        "id_methods_text": "، ".join(methods[:-1]) + (" و" if len(methods) > 1 else "") + methods[-1],
        "employees": q.employee_count, "employees_text": f"{q.employee_count:,}",
        "users": q.users_count, "users_text": f"{q.users_count:,}",
        "cycle_label": BILLING_CYCLES.get(cycle, "سنوي"),
        "duration_text": duration_text(cycle, q.period_count),
        "bonus_months": q.bonus_months, "bonus_text": months_text(q.bonus_months),
        "total_months_text": months_text(base_months + q.bonus_months),
        "price_unit": "/ سنويًا" if cycle == "annual" else "/ شهريًا",
        "price_text": fmt_money(n["price_per_employee"]),
        "gross_text": fmt_money(n["total"] if include_vat else n["subtotal"]),
        "subtotal_text": fmt_money(n["subtotal"]),
        "vat_text": fmt_money(n["vat"]),
        "total_text": fmt_money(n["total"]),
        "vat_rate_text": fmt_money(q.vat_rate),
        "include_vat": include_vat,
        "notes": q.notes,
        "terms": terms,
    }


def company_info(s: AppSettings) -> dict:
    return {
        "name": s.quote_company_name, "cr": s.quote_cr, "vat": s.quote_vat_number, "address": s.quote_address,
        "phone": s.quote_phone, "email": s.quote_email, "website": s.quote_website,
        "bank_name": s.quote_bank_name, "bank_account_name": s.quote_bank_account_name,
        "bank_account_no": s.quote_bank_account_no, "bank_iban": s.quote_bank_iban,
    }


_ASSETS: dict[str, str] = {}


def pdf_assets() -> dict[str, str]:
    """Font + logo as data: URIs, so the page is self-contained (as in DS)."""
    if _ASSETS:
        return _ASSETS
    b64 = lambda p: base64.b64encode(p.read_bytes()).decode("ascii")  # noqa: E731
    faces = []
    for weight in (400, 500, 700):
        for subset, rng in (("arabic", "U+0600-06FF, U+0750-077F, U+0870-08FF, U+FB50-FDFF, U+FE70-FEFF, U+200C-200E"),
                            ("latin", "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+2000-206F, U+20AC, U+2122, U+2212")):
            f = QUOTE_STATIC_DIR / f"ibm-plex-sans-arabic-{subset}-{weight}-normal.woff2"
            if f.exists():
                faces.append("@font-face{font-family:'DSQuote';font-style:normal;font-weight:%d;"
                             "src:url(data:font/woff2;base64,%s) format('woff2');unicode-range:%s}" % (weight, b64(f), rng))
    logo, mark = QUOTE_STATIC_DIR / "company_logo.png", QUOTE_STATIC_DIR / "company_mark.png"
    _ASSETS.update({"font_css": "\n".join(faces),
                    "logo_uri": f"data:image/png;base64,{b64(logo)}" if logo.exists() else "",
                    "mark_uri": f"data:image/png;base64,{b64(mark)}" if mark.exists() else ""})
    return _ASSETS


_JINJA = Environment(loader=FileSystemLoader(str(APP_DIR / "templates")), autoescape=select_autoescape(["html"]))

# Shown on the preview page only (hidden when printing): saves the two A4 pages as PDF.
_PRINT_BAR = """<div id="kla-print" style="position:fixed;top:10px;left:10px;z-index:9;display:flex;gap:8px;font-family:Tahoma,sans-serif" dir="rtl">
<button onclick="window.print()" style="padding:10px 16px;border:0;border-radius:10px;background:#0b2a63;color:#fff;font-weight:700;cursor:pointer">حفظ PDF / طباعة</button>
<span style="align-self:center;background:#fff8e1;color:#7c6318;padding:6px 10px;border-radius:8px;font-size:12px">في نافذة الطباعة اختر «حفظ كـ PDF»</span></div>
<style>@media print{#kla-print{display:none!important}} @media screen{body{background:#e9edf5!important} .page{margin:16px auto;box-shadow:0 4px 24px rgba(0,0,0,.15)}}</style>"""


def render_quote_html(q: QuoteIn, s: AppSettings, *, print_bar: bool = True, today: date | None = None) -> str:
    html = _JINJA.get_template("quote_pdf.html").render(q=quote_view(q, s, today), co=company_info(s), assets=pdf_assets())
    return html.replace("<body>", "<body>" + _PRINT_BAR, 1) if print_bar else html


# --------------------------------------------------------------- messages (DS _quote_share_text)
def bank_lines(s: AppSettings) -> list[str]:
    """Bank block for the WhatsApp / e-mail text, so the customer can copy the IBAN from the chat."""
    rows = [("البنك", s.quote_bank_name), ("اسم الحساب", s.quote_bank_account_name),
            ("رقم الحساب", s.quote_bank_account_no), ("الآيبان (IBAN)", s.quote_bank_iban)]
    rows = [(k, v.strip()) for k, v in rows if v and v.strip()]
    return ["بيانات التحويل:", *[f"{k}: {v}" for k, v in rows]] if rows else []


def share_text(q: QuoteIn, s: AppSettings) -> str:
    n = compute(q)
    greet = q.contact_name or q.company_name
    lines = [
        f"السلام عليكم {greet}،", "",
        f"يسعدنا مشاركتكم عرض سعر نظام {s.quote_product or 'رصد التواجد'}.",
        f"عدد الموظفين: {q.employee_count:,}",
        f"المدة: {duration_text(q.billing_cycle, q.period_count)}" + (
            f" + {months_text(q.bonus_months)} مجانًا" if q.bonus_months else ""),
        f"الإجمالي: {fmt_money(n['total'])} ر.س شامل الضريبة.",
    ]
    bank = bank_lines(s)
    if bank:
        lines += ["", *bank]
    lines += ["", "نسعد بخدمتكم،", s.quote_company_name or s.agent_owner]
    return "\n".join(lines)


def email_subject(q: QuoteIn, s: AppSettings) -> str:
    return f"عرض سعر نظام {s.quote_product or 'رصد التواجد'} - {q.company_name}"


def mailto_url(to: str, subject: str, body: str) -> str:
    return f"mailto:{quote(to.strip(), safe='@,')}?subject={quote(subject)}&body={quote(body)}"


def result_note(q: QuoteIn, channel: str, recipient: str) -> str:
    n = compute(q)
    return "\n".join([
        f"تم إرسال عرض السعر عبر {CHANNELS[channel]} إلى {recipient}",
        f"المنشأة: {q.company_name}",
        f"عدد الموظفين: {q.employee_count:,}",
        f"المدة: {duration_text(q.billing_cycle, q.period_count)} ({BILLING_CYCLES.get(q.billing_cycle, 'سنوي')})",
        f"الإجمالي: {fmt_money(n['total'])} ر.س شامل الضريبة",
    ])


# --------------------------------------------------------------- service
class QuoteService:
    def __init__(self, db: Database, settings: SettingsService, results: ResultService) -> None:
        self.db = db
        self.settings = settings
        self.results = results

    def _cache(self, fingerprint: str):
        with self.db.session() as s:
            row = LeadCacheRepository(s).get(fingerprint)
        if row is None:
            raise AgentError("LEAD_NOT_IN_QUEUE", "العميل غير موجود في قائمة العمل. حدّث القائمة.", actions=["retry"])
        return row

    def options(self, fingerprint: str) -> dict:
        """Defaults for the quotation window, pre-filled from the current customer."""
        c = self._cache(fingerprint)
        odoo = OdooLead.from_dict(c.odoo_data) if c.odoo_data else None
        return self._options(c.company_name, odoo, c.phone_raw)

    def options_manual(self, lead: QuoteManualIn) -> dict:
        """Same window for a customer opened from the Odoo search (not linked to a sheet row)."""
        odoo = OdooLead(id=lead.odoo_id, name=lead.company_name, company_name=lead.company_name,
                        contact_name=lead.contact_name, email=lead.email, phone=lead.phone, mobile=lead.mobile)
        return self._options(lead.company_name, odoo, "")

    def _options(self, company: str, odoo: OdooLead | None, sheet_phone: str) -> dict:
        s = self.settings.get()
        numbers: list[dict] = []
        for label, raw in (("Mobile في Odoo", odoo.mobile if odoo else ""), ("Phone في Odoo", odoo.phone if odoo else ""),
                           ("Google Sheet", sheet_phone)):
            chk = check_phone(raw)
            if chk["tel"] and chk["kind"] in ("mobile", "international") and all(n["tel"] != chk["tel"] for n in numbers):
                numbers.append({"label": label, "raw": raw.strip(), "tel": chk["tel"]})
        today = localnow().date()
        missing = [label for key, label in (("quote_company_name", "اسم المنشأة"), ("quote_vat_number", "الرقم الضريبي"),
                                            ("quote_bank_iban", "IBAN")) if not getattr(s, key).strip()]
        return {
            "defaults": {
                "company_name": company, "contact_name": odoo.contact_name if odoo else "",
                "email": odoo.email if odoo else "", "mobile": numbers[0]["raw"] if numbers else "",
                "package_name": s.quote_default_package, "face": False, "voice": False,
                "employee_count": 1, "users_count": 1, "billing_cycle": "annual", "period_count": 1, "bonus_months": 0,
                "price_per_employee": s.quote_default_price, "vat_rate": s.quote_vat_rate,
                "prices_include_vat": s.quote_prices_include_vat, "total_mode": "auto", "total": None,
                "valid_until": (today + timedelta(days=s.quote_validity_days)).isoformat(), "notes": "",
            },
            "numbers": numbers, "packages": PACKAGES, "billing_cycles": BILLING_CYCLES,
            "product": s.quote_product, "dry_run": s.dry_run, "company_missing": missing, "bank_lines": bank_lines(s),
        }

    def calculate(self, q: QuoteIn) -> dict:
        n = compute(q)
        return {k: float(v) for k, v in n.items()} | {"total_text": fmt_money(n["total"])}

    def preview_html(self, q: QuoteIn) -> str:
        return render_quote_html(q, self.settings.get())

    async def send(self, fingerprint: str, body: QuoteSendIn) -> dict:
        """Build the WhatsApp / mailto link and save ``QUOTE_SENT`` (Odoo note + sheet) via ResultService."""
        c = self._cache(fingerprint)
        return await self._send(body, ResultIn(
            idempotency_key=body.idempotency_key, fingerprint=c.fingerprint, odoo_lead_id=c.odoo_lead_id,
            result_code=RESULT_CODE, note=""))

    async def send_manual(self, odoo_id: int, body: QuoteSendIn) -> dict:
        """Customer opened from the Odoo search: same send; the result goes to Odoo only (no sheet row)."""
        return await self._send(body, ResultIn(
            idempotency_key=body.idempotency_key, odoo_lead_id=odoo_id, result_code=RESULT_CODE, note="",
            manual_company=body.company_name.strip(), manual_phone=body.manual_phone or body.tel or body.mobile))

    async def _send(self, body: QuoteSendIn, result_in: ResultIn) -> dict:
        s = self.settings.get()
        if not body.company_name.strip():
            raise AgentError("QUOTE_COMPANY", "اكتب اسم المنشأة.")
        message = body.message.strip() or share_text(body, s)
        if body.channel == "whatsapp":
            chk = check_phone(body.tel)
            if not chk["tel"]:
                raise AgentError("PHONE_INVALID", f"رقم الواتساب ({body.tel or '—'}) غير صحيح.")
            url, recipient = wa_url(chk["tel"], message), chk["raw"]
        else:
            to = body.email_to.strip()
            if "@" not in to:
                raise AgentError("EMAIL_INVALID", "اكتب بريد المستلم بشكل صحيح.")
            url, recipient = mailto_url(to, body.subject.strip() or email_subject(body, s), message), to
        result = await self.results.save(result_in.model_copy(update={"note": result_note(body, body.channel, recipient)}))
        log.info("Quote %s for %s via %s total=%s dry_run=%s", "re-sent" if result.get("duplicate") else "sent",
                 body.company_name, body.channel, compute(body)["total"], result.get("dry_run"))
        return {"url": url, "channel": body.channel, "total_text": fmt_money(compute(body)["total"]), "result": result}
