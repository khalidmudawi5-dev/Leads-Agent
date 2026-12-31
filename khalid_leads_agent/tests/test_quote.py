"""Quotation («عرض السعر»): DS calculation, PDF page, WhatsApp link / mailto, result QUOTE_SENT (mock Odoo + sheet)."""
import asyncio
from datetime import date
from decimal import Decimal
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from app.errors import AgentError
from app.main import create_app
from app.schemas.api import QuoteIn, QuoteSendIn
from app.services import quote_service as qs
from app.services.settings_service import RESULT_CODES
from tests.conftest import VALIDATIONS, make_container
from tests.test_results import prepare

FIRST = "مؤسسة الاختبار الأولى"
SENT = "تم إرسال عرض السعر"
H = {"X-KLA": "1"}


def allow_quote_status(sheet):
    """The real sheet needs «تم إرسال عرض السعر» in its dropdown (or QUOTE_SENT mapped to an existing value)."""
    sheet.validations = {**VALIDATIONS, ("Leads", 3): VALIDATIONS[("Leads", 3)] + [SENT]}


def send_body(**kw):
    base = dict(company_name=FIRST, employee_count=50, price_per_employee=100, channel="whatsapp",
                tel="0561234567", idempotency_key="quote-key-0001")
    base.update(kw)
    return QuoteSendIn(**base)


# ---------------------------------------------------------------- DS calculation
@pytest.mark.parametrize("args, expected", [
    # employees, price, cycle, periods, vat, price incl. VAT, manual total -> subtotal, vat, total
    ((50, 100, "annual", 1, 15, True, None), ("4347.83", "652.17", "5000.00")),
    ((10, 100, "annual", 2, 15, False, None), ("2000.00", "300.00", "2300.00")),
    ((7, 35, "monthly", 3, 15, True, None), ("639.13", "95.87", "735.00")),
    ((5, 100, "annual", 1, 0, True, None), ("500.00", "0.00", "500.00")),
    ((5, 100, "annual", 1, 15, True, "1150"), ("1000.00", "150.00", "1150.00")),
])
def test_calculate_totals_matches_ds(args, expected):
    t = qs.calculate_totals(*args)
    assert (str(t["subtotal"]), str(t["vat"]), str(t["total"])) == expected


def test_arabic_digits_and_manual_total_recalculate_price():
    assert qs.to_decimal("١٬٢٥٠٫٥") == Decimal("1250.5")
    n = qs.compute(QuoteIn(company_name="x", employee_count=10, period_count=2, price_per_employee=1,
                           total_mode="manual", total=2300, prices_include_vat=True))
    assert n["total"] == Decimal("2300.00") and n["price_per_employee"] == Decimal("115.00")


def test_text_helpers_match_ds():
    assert qs.fmt_money(1400) == "1,400" and qs.fmt_money("1400.5") == "1,400.50"
    assert qs.duration_text("annual", 1) == "سنة واحدة" and qs.duration_text("annual", 2) == "سنتان"
    assert qs.duration_text("monthly", 3) == "3 أشهر" and qs.duration_text("monthly", 12) == "12 شهرًا"
    assert qs.months_text(14) == "14 شهرًا" and qs.arabic_date(date(2026, 10, 27)) == "27 أكتوبر 2026"


def test_result_code_is_seeded_and_editable(container):
    assert ("QUOTE_SENT", SENT, SENT) in RESULT_CODES
    item = next(i for i in container.mappings.statuses() if i["code"] == "QUOTE_SENT")
    assert item["label"] == SENT and item["sheet_value"] == SENT
    container.mappings.save_statuses([{**i, "sheet_value": "مهتم"} if i["code"] == "QUOTE_SENT" else i
                                      for i in container.mappings.statuses()])
    assert container.mappings.status_sheet_value("QUOTE_SENT") == "مهتم"


# ---------------------------------------------------------------- PDF page
def test_quote_page_is_ds_design_with_numbers_and_company(container):
    container.settings.update({"quote_company_name": "شركة عالم الحلول", "quote_bank_iban": "SA0000000000000000000000",
                               "quote_terms": "الدفع مقدمًا"})
    html = qs.render_quote_html(QuoteIn(company_name="<b>منشأة</b>", employee_count=1250, face=True,
                                        price_per_employee=100), container.settings.get(), today=date(2026, 12, 31))
    assert "@page{size:A4" in html and "DSQuote" in html and "data:font/woff2;base64," in html
    assert "&lt;b&gt;منشأة&lt;/b&gt;" in html and "<b>منشأة</b>" not in html  # escaped
    assert "1,250" in html and "125,000" in html and "شركة عالم الحلول" in html and "الدفع مقدمًا" in html
    assert "31 ديسمبر 2026" in html and "بصمة الإصبع وبصمة الوجه" in html
    assert "window.print()" in html  # «حفظ PDF» button (hidden when printing)


def test_options_prefill_from_current_customer(container):
    lead = prepare(container)
    o = container.quotes.options(lead["fingerprint"])
    assert o["defaults"]["company_name"] == FIRST and o["defaults"]["employee_count"] == 1
    assert o["defaults"]["price_per_employee"] == 100 and o["defaults"]["vat_rate"] == 15
    assert o["numbers"][0]["tel"] == "+966561234567" and o["defaults"]["mobile"]
    assert o["company_missing"] == []  # DS's company and bank block is there from the start
    container.settings.update({"quote_bank_iban": ""})
    assert container.quotes.options(lead["fingerprint"])["company_missing"] == ["IBAN"]


# ---------------------------------------------------------------- sending + result
def test_whatsapp_send_saves_quote_sent_in_odoo_and_sheet(container, sheet, odoo):
    allow_quote_status(sheet)
    lead = prepare(container)
    res = asyncio.run(container.quotes.send(lead["fingerprint"], send_body()))
    assert res["url"].startswith("https://api.whatsapp.com/send?phone=966561234567&text=")
    text = unquote(res["url"].split("text=", 1)[1])
    assert "5,000 ر.س شامل الضريبة" in text and "عدد الموظفين: 50" in text
    r = res["result"]
    assert r["status"] == "done" and not r["dry_run"] and r["odoo_note_status"] == "success"
    body = odoo.notes[0]["body"]
    assert SENT in body and f"المنشأة: {FIRST}" in body and "عدد الموظفين: 50" in body and "الإجمالي: 5,000 ر.س" in body
    row = sheet.sheets["Leads"][1]
    assert row[3] == SENT and "عرض السعر" in row[9]  # «حالة المتابعة» + notes column


def test_same_key_and_duplicate_window_do_not_write_twice(container, sheet, odoo):
    allow_quote_status(sheet)
    lead = prepare(container)
    first = asyncio.run(container.quotes.send(lead["fingerprint"], send_body()))
    again = asyncio.run(container.quotes.send(lead["fingerprint"], send_body()))  # double click: same key
    assert again["result"]["duplicate"] and again["url"] == first["url"]
    other = asyncio.run(container.quotes.send(lead["fingerprint"], send_body(
        channel="email", email_to="client@example.com", idempotency_key="quote-key-0002")))
    assert other["result"]["duplicate"]  # same lead + same result within the duplicate window
    assert len(odoo.notes) == 1 and len(sheet.write_calls) == 1


def test_dry_run_opens_link_but_writes_nothing(container, sheet, odoo):
    allow_quote_status(sheet)
    container.settings.update({"dry_run": True})
    lead = prepare(container)
    res = asyncio.run(container.quotes.send(lead["fingerprint"], send_body()))
    assert res["url"].startswith("https://api.whatsapp.com/send?phone=") and res["result"]["dry_run"]
    assert res["result"]["odoo_note_status"] == "dry_run" and odoo.notes == [] and sheet.write_calls == []
    assert any(c["new"] == SENT for c in res["result"]["preview"]["sheet"])


def test_status_missing_from_sheet_dropdown_is_blocked_not_lost(container, sheet, odoo):
    lead = prepare(container)  # default dropdown has no «تم إرسال عرض السعر»
    res = asyncio.run(container.quotes.send(lead["fingerprint"], send_body()))
    r = res["result"]
    assert r["odoo_note_status"] == "success" and r["sheet_status"] in ("failed", "blocked")
    assert r["status"] == "partial" and r["errors"] and sheet.sheets["Leads"][1][3] == ""  # retry from History


def test_email_link_and_validation(container, sheet):
    allow_quote_status(sheet)
    lead = prepare(container)
    res = asyncio.run(container.quotes.send(lead["fingerprint"], send_body(channel="email", email_to="a@b.sa", message="نص")))
    assert res["url"].startswith("mailto:a@b.sa?subject=") and unquote(res["url"]).endswith("body=نص")
    assert f"عرض سعر نظام رصد التواجد - {FIRST}" in unquote(res["url"])
    for kw, code in ((dict(channel="email", email_to="bad"), "EMAIL_INVALID"), (dict(tel="123"), "PHONE_INVALID"),
                     (dict(company_name="  "), "QUOTE_COMPANY")):
        with pytest.raises(AgentError) as err:
            asyncio.run(container.quotes.send(lead["fingerprint"], send_body(idempotency_key="quote-key-bad1", **kw)))
        assert err.value.code == code


# ---------------------------------------------------------------- HTTP
def test_quote_api_routes(env, sheet, odoo):
    c = make_container(env, sheet, odoo, dry_run=True)
    with TestClient(create_app(c, allowed_hosts=["testserver"])) as client:
        lead = prepare(c)
        fp = lead["fingerprint"]
        assert client.get(f"/api/lead/{fp}/quote", headers=H).json()["defaults"]["company_name"] == FIRST
        calc = client.post("/api/quote/calculate", json={"company_name": "x", "employee_count": 50}, headers=H).json()
        assert calc["total"] == 5000 and calc["total_text"] == "5,000"
        page = client.post("/api/quote/preview", json={"company_name": "x", "employee_count": 3}, headers=H)
        assert page.status_code == 200 and page.headers["content-type"].startswith("text/html") and 'dir="rtl"' in page.text
        r = client.post(f"/api/lead/{fp}/quote/send", headers=H, json={
            "company_name": FIRST, "employee_count": 2, "channel": "whatsapp", "tel": "0561234567",
            "idempotency_key": "quote-http-0001"}).json()
        assert r["url"].startswith("https://api.whatsapp.com/send?phone=") and r["result"]["dry_run"]
        assert client.post("/api/quote/calculate", json={"employee_count": 0}, headers=H).status_code == 422
        assert "btn-quote" in client.get("/static/js/dashboard.js").text
        assert client.get("/static/quote/company_logo.png").status_code == 200


# ---------------------------------------------------------------- customer opened from the Odoo search
def test_odoo_search_customer_gets_the_same_window_and_result(container, sheet, odoo):
    from app.schemas.api import QuoteManualIn
    asyncio.run(container.workflow.current())
    o = container.quotes.options_manual(QuoteManualIn(odoo_id=9, company_name="شركة من Odoo", contact_name="أحمد",
                                                      email="a@example.com", mobile="0551112222"))
    d = o["defaults"]
    assert d["company_name"] == "شركة من Odoo" and d["email"] == "a@example.com" and d["mobile"] == "0551112222"
    assert o["numbers"][0]["label"] == "Mobile في Odoo"
    res = asyncio.run(container.quotes.send_manual(9, send_body(company_name="شركة من Odoo", tel="0551112222",
                                                                idempotency_key="quote-man-0001")))
    r = res["result"]
    assert res["url"].startswith("https://api.whatsapp.com/send?phone=966551112222")
    assert r["odoo_note_status"] == "success" and r["sheet_status"] == "skipped" and sheet.write_calls == []
    body = odoo.notes[0]["body"]
    assert SENT in body and "المنشأة: شركة من Odoo" in body and "الإجمالي: 5,000 ر.س" in body
    again = asyncio.run(container.quotes.send_manual(9, send_body(company_name="شركة من Odoo", tel="0551112222",
                                                                  idempotency_key="quote-man-0001")))
    assert again["result"]["duplicate"] and len(odoo.notes) == 1


def test_odoo_search_quote_routes(env, sheet, odoo):
    c = make_container(env, sheet, odoo, dry_run=True)
    with TestClient(create_app(c, allowed_hosts=["testserver"])) as client:
        o = client.post("/api/manual/quote", headers=H, json={"odoo_id": 2, "company_name": "شركة الأمل"}).json()
        assert o["defaults"]["company_name"] == "شركة الأمل"
        r = client.post("/api/manual/2/quote/send", headers=H, json={
            "company_name": "شركة الأمل", "employee_count": 3, "channel": "email", "email_to": "x@example.com",
            "idempotency_key": "quote-man-route1"}).json()
        assert r["url"].startswith("mailto:x@example.com") and r["result"]["dry_run"]


def test_company_and_bank_block_starts_from_ds_values(container):
    s = container.settings.get()
    assert s.quote_bank_name == "مصرف الراجحي" and s.quote_bank_iban.startswith("SA67")
    html = qs.render_quote_html(QuoteIn(company_name=FIRST, employee_count=2), s, today=date(2026, 1, 1))
    assert "مصرف الراجحي" in html and s.quote_bank_iban in html and s.quote_vat_number in html


def test_blank_bank_fields_saved_by_2_10_0_are_filled_once(env, sheet, odoo):
    from app.models import SettingEntry
    from app.repositories.settings_repo import SettingsRepository
    c = make_container(env, sheet, odoo)
    with c.db.session() as db:  # as 2.10.0 left it: the tab saved with empty fields, one field edited
        SettingsRepository(db).set_many({"quote_bank_iban": "", "quote_cr": "", "quote_bank_name": "بنك آخر"})
        db.delete(db.get(SettingEntry, "quote_defaults_v2101"))
    c.settings.seed()
    c.settings.invalidate()
    s = c.settings.get()
    assert s.quote_bank_iban == "SA6780000599608014544776" and s.quote_cr == "1010248228"  # blanks filled
    assert s.quote_bank_name == "بنك آخر"  # an edit is kept
    c.settings.update({"quote_bank_iban": ""})
    c.settings.seed()
    c.settings.invalidate()
    assert c.settings.get().quote_bank_iban == ""  # only once: clearing it later is respected


def test_message_carries_the_bank_block_for_copying(container):
    lead = prepare(container)
    o = container.quotes.options(lead["fingerprint"])
    assert o["bank_lines"][0] == "بيانات التحويل:" and "الآيبان (IBAN): SA6780000599608014544776" in o["bank_lines"]
    res = asyncio.run(container.quotes.send(lead["fingerprint"], send_body(idempotency_key="quote-bank-0001")))
    text = unquote(res["url"].split("text=", 1)[1])
    assert "البنك: مصرف الراجحي" in text and "رقم الحساب: 599000010006084544776" in text
    assert "SA6780000599608014544776" in text
    container.settings.update({k: "" for k in ("quote_bank_name", "quote_bank_account_name",
                                               "quote_bank_account_no", "quote_bank_iban")})
    assert "بيانات التحويل" not in qs.share_text(send_body(), container.settings.get())
