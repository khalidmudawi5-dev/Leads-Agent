# Test Report — Khalid Leads Agent 1.2.0

## Update 2.11.0 (2026-12-31): public link through Tailscale Funnel

**Result:** ✅ **239 passed, 20 skipped**.

- `PUBLIC_LINK=true` lets the agent answer its `*.ts.net` Funnel name. Such a request reaches the agent from 127.0.0.1, so it is re-labelled as an outside client before any check: it needs the sign-in (refused while no password is set), never gets the PC's privileges (clipboard, username hint), and cannot stop the agent, change the sign-in or touch the Google keys. Wrong passwords lock that outside client only. Off by default. Tests: `tests/test_public_link.py`.

## Update 2.10.2 (2026-12-31): bank details in the WhatsApp / e-mail text

**Result:** ✅ **233 passed, 20 skipped**.

- The quotation message carries «بيانات التحويل» (bank, account name, account no., IBAN) as plain text, so the customer copies the IBAN straight from the chat. Lines left empty in Settings are left out. Test: `test_message_carries_the_bank_block_for_copying`. Checked in Chromium; 0 JS errors.

## Update 2.10.1 (2026-12-31): company and bank block of the quotation from DS

**Result:** ✅ **232 passed, 20 skipped**.

- The PDF's company, bank (bank, account name, account no., IBAN) and terms now start from the same values as DS (`ds/settings_store.py`), editable in Settings → عرض السعر. Fields left empty by 2.10.0 are filled once; edits are kept. Tests: `test_company_and_bank_block_starts_from_ds_values`, `test_blank_bank_fields_saved_by_2_10_0_are_filled_once`.

## Update 2.10.0 (2026-12-31): «إرسال عرض السعر» (DS calculation and PDF design)

**Result:** ✅ **230 passed, 20 skipped** (the skipped tests need Chromium for Playwright in the test environment).

- Button on the queue card and on the Odoo-search card (shortcut Q). Same window, DS calculation, two-page PDF, WhatsApp / e-mail; the result `QUOTE_SENT` («تم إرسال عرض السعر») is saved through `ResultService` (Odoo note + sheet status; Odoo only for an Odoo-search customer). Dry Run, idempotency and the duplicate window apply. Tests: `tests/test_quote.py`. UI checked in Chromium with demo data; 0 JS errors.

## Update 2.9.1 (2026-10-14): «نوع النظام» (Medium) in search / link / choose windows

- The shared candidates table (manual Odoo search, several matches, «ربط العميل», duplicates before adding) has a «Medium (نوع النظام)» column; the lead card label reads «Medium (نوع النظام)». Tests: `test_search_results_carry_medium` (real Chromium + fake Odoo), `test_manual_search_returns_medium`. UI checked in Chromium; 0 JS errors.

## Update 2.9.0 (2026-10-14): one line again — merged the other session's 2.7.x with 2.8.0

**Result:** ✅ **229 passed, 1 skipped**.

- Both sessions had built end-of-day summary, Odoo stage per result, follow-up reminders and the Odoo number on the card. One implementation of each is kept: the other session's stage change (no moving back, never out of Won), summary (open follow-ups, who needs WhatsApp, clickable names) and reminders (minutes before + at the time, sound); added on top: per-save stage opt-out and the write-summary line, «تنزيل Excel» and the automatic summary at «day_summary_time», the WhatsApp link that keeps emojis. Settings migration: `odoo_stage_mapping` → `odoo_stage_by_result`.
- Kept from the other session: sign-out after inactivity, earlier attempts counted from the sheet's notes, stages loaded automatically in Status Mapping.
- UI (mocks, Chromium): automatic summary opens once, «حفظ مكاني», «التالي», quick notes, stage line in the write summary, save; 0 JS errors.

## Update 2.8.0 (2026-10-14): where did I stop? — pin, per-filter resume, WhatsApp markers

**Result:** ✅ **214 passed, 1 skipped**.

- `test_queue_and_session.py::test_bookmarks_per_status_filter`: the last customer reached is remembered per status filter; a pin with a note; another filter has its own place; switching back resumes at the 3rd customer instead of the top; «اذهب للعلامة»; delete pin.
- `test_queue_and_session.py::test_whatsapp_hide_days_and_card_marker`: the card shows the last WhatsApp (template, count); with «hide for 1 day» a customer messaged today leaves the queue; 0 shows everyone again.
- UI (mocks, Chromium, desktop + 390px phone): «📌 حفظ مكاني» (button and `K`), the bookmark bar with «اذهب للعلامة» / ✕, the WhatsApp-hide select; 0 JS errors.

## Update 2.7.3 (2026-10-14): WhatsApp emojis arrive intact

**Result:** ✅ **212 passed, 1 skipped**.

- Field report: template emojis looked right in the agent but arrived in WhatsApp as «�». The `wa.me` short link loses 4-byte emojis in its redirect; the agent now opens `https://api.whatsapp.com/send?phone=…&text=…` (also for the day summary). `test_outreach.py::test_whatsapp_link_keeps_emojis` checks an exact round trip of Arabic text, `*bold*`, `&`, `%` and 🌷👋✅.

## Update 2.7.2 (2026-10-14): customer card shows the Odoo number when the sheet cell is empty

- Field report: the card showed no number for a customer whose «رقم الجوال» cell is empty in the sheet although Odoo has a valid Mobile. The card (and «نسخ الرقم») now falls back to the number the call uses (phone check target, else Odoo mobile/phone) with a «من Odoo · فارغ في الـSheet» tag; nothing is written to the sheet. Checked the fallback order with node; 211 tests still pass.

## Update 2.7.1 (2026-10-14): rows no longer grow in Google Sheets

**Result:** ✅ **211 passed, 1 skipped**.

- Field report: after saving a note the row became taller than the others (Google auto-fits rows without a fixed height). After every real write the row is set to the tab's normal height (most common row height, or the configured pixels).
- `test_sheet_safety.py::test_row_keeps_normal_height_after_write`, `test_fix_owner_row_heights_touches_only_owner_rows` (other people's rows untouched, Dry Run counts only), `test_height_failure_never_breaks_the_save`.

## Update 2.7.0 (2026-10-11): merged with 2.6.0 (other session) + quick notes, Odoo stage per result, follow-up reminders, report → queue, day summary

**Result:** ✅ **208 passed, 1 skipped** (after merging 2.6.0: login, WhatsApp attachments, follow-up as an action, link to another lead).

- Merge notes: WhatsApp keeps both the attachment flow and auto-next; when the browser blocks the WhatsApp tab and a file is attached, the attachment dialog offers «فتح واتساب». The lead card's «التالي» button got its own id (`btn-step-next`) so the «العميل التالي» button shown after a save works again. Reminders now also cover follow-ups scheduled with any result.

- `test_results.py::test_result_moves_odoo_stage` / `test_stage_not_changed_in_dry_run`: mapped stage applied after the note; unknown stage → warning while the note and sheet still succeed; per-save opt-out; Dry Run changes nothing.
- `test_browser_adapter.py::test_set_stage_via_rpc` (real Chromium + fake Odoo): stages listed in order, case-insensitive match, no write when already there, unknown stage message.
- `test_reminders.py`: reminder inside the lead time, not before; date-only uses the default time; upcoming not reminded; switch off; time validation; day summary numbers / interested / tomorrow / text; quick notes and stage-mapping validation; a report status list becomes the queue starting from its first customer.
- UI (mocks, Chromium): quick-note chips fill the note; write summary shows «مرحلة Odoo ← …»; reminder card appears after a due follow-up and opens the customer; day summary modal; Status Mapping shows stage selects from Odoo; «ابدأ الاتصال» sets the filter and opens the first customer; 0 JS errors.

## Update 2.7.0-b (2026-10-08): «التالي / السابق», WhatsApp → next fix

**Result:** ✅ **174 passed, 1 skipped**.

- Field report: after WhatsApp the page stayed on the same customer. Cause: when the browser blocks the new tab (or on the phone) the dashboard itself navigated to wa.me and coming back showed the cached old page. Now the next customer is rendered first, a «فتح واتساب» link is offered when the popup is blocked, and a cached page reloads on return.
- `test_queue_and_session.py::test_step_next_and_previous_within_selected_statuses`: next / previous / wrap-around inside the selected statuses only; position `n من total`; remembered as current.
- `test_queue_and_session.py::test_next_after_skip_continues_from_current_position`: after a skip (also used by WhatsApp) the following customer is shown, not the top of the list.
- UI (mocks, Chromium): buttons and `N` / `B` keys; WhatsApp with a blocked popup keeps the dashboard and shows the next customer, also after reload; 0 JS errors.

## Update 2.7.0-a (2026-10-08): customer report by status (Excel / PDF), one-line sheet notes, WhatsApp → next

**Result:** ✅ **172 passed, 1 skipped** (display-only browser test).

- `test_reports.py::test_customer_report_*`: rows filtered by status (incl. empty), Odoo fields (contact, e-mail, phones, UTM Source, link) for linked and phone-matched customers, not-in-Odoo rows kept, logged-out Odoo → sheet-only with a warning, read-only (no sheet/Odoo writes); API JSON, Excel (openpyxl), PDF and print page.
- `test_browser_adapter.py::test_render_pdf_with_headless_browser`: real headless Chromium prints the Arabic report to a valid PDF without opening the Odoo window. PDF checked visually (RTL table, Arabic shaping).
- `test_notes.py`: one line, no name/time by default; optional stamp; " | " separator. e2e: the sheet cell becomes `ملاحظة قديمة | العميل مهتم بنظام رصد التواجد - موعد المتابعة: 2026-10-01 10:00`.
- `test_outreach.py::test_whatsapp_moves_to_next_customer`: the next customer is returned, the previous one is skipped for today with the WhatsApp reason; `next: false` stays.
- UI (mocks, Chromium, desktop + 390px phone): status chips, report table, Excel and PDF downloads; 0 JS errors.

## Update 2.2.0 (2026-10-04): source from Odoo UTM Source, written to the sheet automatically

**Result:** ✅ **165 passed, 2 skipped** (display-only browser test; same as before).

- `test_browser_adapter.py::test_utm_source_field_detection`: label "UTM Source" (any spacing), `x_utm_source_id`-style names, the setting override, and fallback to `source_id`; html fields ignored.
- `test_browser_adapter.py::test_lead_reads_utm_source_field`: the fake Odoo has a Studio field "UTM Source" (`Meta / Leads`) that differs from Source (`Meta`); the lead's `utm_source` comes from it. Creating a lead also fills it.
- `test_mappings.py`: mapping uses UTM Source only; Source alone never matches.
- `test_results.py::test_auto_source_*`: the source cell (one cell) is written on match; not again when already equal; nothing in Dry Run or for an unmapped value; owner changed → blocked with a warning.
- e2e (real Chromium + fake Odoo): after the search the sheet's «مصدر العميل» already holds `Meta || Leads` and a notice is returned.

## Update 1.3.0 (2026-09-29): fast, smart call button

**Result:** ✅ **108 passed, 0 failed**.

- `check_phone()` (13 parametrized cases in `test_phone.py`): mobile / landline / unified / international; missing or extra digit, letters, empty, unknown format (error); fake-looking, several numbers in one field, international (warning).
- `test_api.py::test_fast_call_is_default_and_skips_the_browser`: fast mode is the default, the `tel:` URI goes straight to the OS handler, no Odoo page navigation.
- `test_api.py::test_wrong_odoo_number_is_reported_and_blocked`: the lead card reports the Odoo number is one digit short and differs from the sheet; the call is refused (409 `PHONE_INVALID`, nothing dialed, not logged as a system error) with actions call the sheet number / call anyway / open Odoo; both alternatives dial the right URI.
- Browser check (mocks): red badge + problem list on the card, `C` opens the warning dialog, "call the sheet number" starts the call; 0 JS errors.

## Update 1.2.1 (2026-09-29): sheet header robustness

**Result:** ✅ **93 passed, 0 failed**.

Field report: Odoo note saved, sheet update failed with "column اسم المنشأة not found" although the queue had been read. The fresh read before each write looked for the header only in the configured row.
- The header is now also searched in the first 15 rows when the configured row does not contain all required columns (rows inserted above the header by a teammate); row numbers are computed from the header actually found (`test_rows_inserted_above_header_between_read_and_write`).
- Header matching ignores invisible RTL/LTR marks and أ/ا ة/ه ى/ي variants (`test_header_with_invisible_marks_and_letter_variants`).
- The error now lists the headers actually found, and the full header row is logged (`test_missing_column_error_lists_found_headers`).

## Update 1.2.0 (2026-09-29): saving clarity and source auto-match

**Result:** ✅ **90 passed, 0 failed**.

- Source: an Odoo source/medium that is *identical* (after normalization: case, spaces, `/ | || -`) to exactly one value of the sheet's source dropdown is used automatically (`auto: true`). Saved mappings still win; ambiguous or different values still require the user's choice (`test_mappings.py`, `test_results.py::test_source_auto_matched_to_identical_sheet_value`, e2e).
- UI (headless Chromium, mocks): with Dry Run ON the result panel shows what *would* be written; the Dry Run dialog offers "stop Dry Run and save for real"; the real save wrote the Odoo note and the sheet (history: `success / success`); per-system outcome badges shown; 0 JavaScript errors.


## Update 1.1.0 (2026-09-29): modern UI, Chatter history, live sync, keyboard shortcuts, status filter

**Result:** ✅ **89 passed, 0 failed** (Python 3.11, Playwright 1.x with headless Chromium).

| New / changed test | Covers |
|---|---|
| `test_browser_adapter.py::test_chatter_history_and_activities` | Full chatter read from the fake Odoo: note, stage tracking (old → new), system message, newest first; HTML bodies to text; planned activities |
| `test_browser_adapter.py::test_live_signature_changes_on_any_odoo_edit` | Signature is `None` before the browser starts (never launched for polling), stable without changes, and changes on a field edit, a new chatter note and a new activity |
| `test_browser_adapter.py::test_dom_chatter_fallback` | Chatter read from the page (author, date, body) when RPC is not used |
| `test_api.py::test_live_sync_refreshes_lead_when_odoo_changes` | `/api/lead/{fp}/live`: baseline, no change, change → refreshed lead + cache updated; manual-mode endpoint; logged-out polling returns quietly with no error log |
| `test_api.py::test_live_sync_can_be_disabled` | Setting `live_sync_enabled = false` |
| `test_api.py::test_pages_and_static` | Also serves the bundled Tajawal font files |
| `test_api.py::test_status_filter_choose_what_the_queue_looks_for` | Status filter: options = empty cell + sheet dropdown values with the owner's row counts; choosing «مهتم» only switches the queue at once; «مهتم + لم يتم الرد + (فارغ)» saved; empty selection rejected with an Arabic message; no sheet writes |

Manual UI check (headless Chromium, 1600×1000, `USE_MOCKS=true`): dashboard, Chatter timeline, shortcuts help (`?`), result panel via `R` then `5`, dark mode via `Alt+D`, live polling every 5 s, Tajawal loaded (`document.fonts.check`), **0 JavaScript errors**.

---

## Original report (1.0.0)

**Date:** 2026-09-28
**Result:** ✅ **81 passed, 0 failed**. The run used a clean virtual environment installed only from `requirements.txt`.

## Environment

| Item | Value |
|---|---|
| Python | 3.12.3 |
| FastAPI / Uvicorn | 0.141.1 / 0.54.0 |
| SQLAlchemy | 2.1.1 |
| Playwright | 1.63.0, with headless Chromium for the browser tests |
| Google libs | google-api-python-client 2.200.0, google-auth 2.58.1, google-auth-oauthlib 1.4.1 |
| pytest | 9.1.1 |
| Lint | `ruff check` (E, F, W, B, UP): all checks passed |

The tests use **only mocks and fictional data**:
- `InMemorySheetsClient` stands in for Google Sheets. It records every write, so tests can assert that no other cell changed.
- `MockOdooAdapter` stands in for Odoo.
- A local **fake Odoo server** (`tests/fake_odoo/server.py`) serves Odoo 17/18-like pages and `/web/dataset/call_kw`. The real Playwright adapter is exercised against it.

No production Google Sheet or Odoo data is used.

## Results by area

| File | Tests | Requirement covered |
|---|---|---|
| `test_phone.py` | 15 | Phone normalization: `0561234567`, `966561234567`, `+966561234567`, `+966 56 123 4567`, `05 6123 4567`, `00966…`, Arabic-Indic digits, multiple numbers in one cell |
| `test_mappings.py` | 6 | Status mapping (defaults, update, unmapped blocked); source mapping (normalized keys, specific-first priority, no guessing) |
| `test_notes.py` | 3 | Notes append format `[dd/mm/yyyy HH:MM - خالد]`; old text preserved; Append Notes option |
| `test_sheet_safety.py` | 13 | **Safe row update**: columns located by header text; only changed cells written; formulas and other rows untouched; row moved is re-found by company + phone; **owner changed → STOP**, also after the row moved; ambiguous or deleted row blocked; dry run writes nothing but is logged; dropdown validation; unchanged values not rewritten; write failure logged |
| `test_queue_and_session.py` | 6 | **Lead ordering** (sheet order, reverse, oldest/newest by date column); configurable Pending Status Values including `(فارغ)`; skip/snooze; **resume session** after restart, by fingerprint (not row number); new session; idempotent DB init |
| `test_matching.py` | 5 | Match priority phone → mobile → company exact → partial; multiple → user choice; partial never auto-opened; never creates leads |
| `test_results.py` | 17 | Real save (Odoo note + sheet + next lead); **Dry Run** preview with no writes; Dry Run ON by default; **duplicate protection** (same key, same lead + result within window, parallel double click); follow-up Activity success and failure (warning, save continues); owner changed → sheet blocked but Odoo note kept; **retry** of failed steps only, with no duplicate notes; manual mode never updates the sheet; manual link only on an unambiguous phone; source mapping saved from the result panel; value outside the dropdown blocked; preview writes nothing |
| `test_api.py` | 9 | FastAPI startup, all HTML routes and static files, setup-wizard redirect, CSRF header / same-origin guard, trusted host, full dry-run flow over HTTP, audit log systems, Arabic errors without stack traces, call-button-missing error actions, settings/mappings API |
| `test_browser_adapter.py` | 6 | **Real Playwright adapter** against the fake Odoo: login required detection + manual login; search by phone and name; open lead; DOM extraction (labels / field names); click Odoo's own `tel:` Call link; **Log note via the UI** (subtype `mail.mt_note`, never Send message) with idempotent re-post; RPC-first note; Activity; diagnostics; DOM snapshot; screenshot `odoo-call-button-not-found-*.png`; relaunch after the user closes the browser; Windows handler call mode |
| `test_e2e_browser.py` | 1 | Complete workflow over HTTP with the real browser adapter: login required, then login, match, Source/Medium read, call, FOLLOW_UP save (note + activity + sheet update with appended notes, formula intact, other user's row untouched), next lead and stats |

## Final validation checklist

| Check | Status |
|---|---|
| Python imports / `compileall` | ✅ |
| FastAPI startup (`run.py`, real mode, first run without credentials: redirect to `/setup`, Arabic messages, no crash) | ✅ |
| SQLite init and migrations (run twice, idempotent) | ✅ |
| HTML routes (`/`, `/setup`, `/settings`, `/history`, `/skipped`, `/errors`, `/diagnostics`) | ✅ |
| Static files (CSS / JS / favicon) | ✅ |
| Dry Run (default ON, preview, no external writes) | ✅ |
| Mocks (Google + Odoo + fake Odoo server) | ✅ |
| Graceful stop endpoint used by `03_stop_agent.bat` (PID file removed) | ✅ |
| UI in headless Chromium at 1920×1080, driven through the dashboard flow (match, call timer, result panel, Dry Run preview, countdown, next lead, multiple-candidates dialog, not-found panel, manual search) and the 9-step setup wizard: **0 JavaScript errors** | ✅ |

## Issues found and fixed during testing

1. The Phone/Mobile columns in the candidates table were misaligned, because `.ltr { display:inline-block }` was applied to `<td>`. Fixed with `td.ltr { display: table-cell }`.
2. There was a missing favicon (404 in the console). Added `/static/favicon.svg`.
3. Previews (the wizard Dry Run Test and the "معاينة" button) were written to the audit log. Now only real Dry Run saves are audited.
4. Two test scenarios had wrong expectations (row index after insertion; ambiguous duplicate setup). The tests were corrected; the product code was already right.
5. A test helper called Playwright from the wrong event loop. Browser calls now always go through the adapter's dedicated browser thread, as in production.

## Not testable in this environment (requires your machine)

- Real Google OAuth consent and a real Google Sheet: the API calls use the official client, and the logic is covered by mocks.
- A real Odoo 18/19 instance: the selectors follow Odoo 17/18 DOM conventions, with fallbacks. If any differ, use the Diagnostics page and `odoo_selectors.py`.
- Microsoft Phone Link / the Windows `tel:` handler, and running the `.bat` files themselves (written for Windows with CRLF line endings).
