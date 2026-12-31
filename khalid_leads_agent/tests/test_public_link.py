"""Public link from anywhere through Tailscale Funnel (PUBLIC_LINK=true): sign-in is the only way in."""
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_container
from tests.test_login import H, PASSWORD, PC, _enable, _login

FUNNEL = "https://khalid-pc.tail1234.ts.net"


def _app(env, sheet, odoo, public_link=True):
    env = env.model_copy(update={"public_link": public_link})
    return create_app(make_container(env, sheet, odoo))


def _funnel(app, ip="203.0.113.7"):
    # Funnel hands the request to the agent from the PC itself, for the *.ts.net name.
    return TestClient(app, client=PC, base_url=FUNNEL, headers={"Tailscale-Funnel-Request": "?1", "X-Forwarded-For": ip})


def _pc(app):
    return TestClient(app, client=PC, base_url="http://127.0.0.1:8765")


def test_off_by_default_refuses_the_public_link(env, sheet, odoo):
    app = _app(env, sheet, odoo, public_link=False)
    with _pc(app) as pc:
        _enable(pc)
    with _funnel(app) as web:
        assert web.get("/").status_code in (400, 403)
        assert web.get("/api/status").status_code in (400, 403)


def test_refused_until_a_password_is_set(env, sheet, odoo):
    app = _app(env, sheet, odoo)
    with _funnel(app) as web:
        r = web.get("/api/status")
        assert r.status_code == 403 and "تسجيل الدخول" in r.text  # the PC stays open, the internet does not


def test_sign_in_then_use_it_like_the_phone(env, sheet, odoo):
    app = _app(env, sheet, odoo)
    with _pc(app) as pc:
        _enable(pc)
    with _funnel(app) as web:
        assert web.get("/api/status").status_code == 401
        page = web.get("/login")
        assert page.status_code == 200 and 'value="khalid"' not in page.text  # no username hint for the internet
        assert _login(web).status_code == 303
        st = web.get("/api/status")
        assert st.status_code == 200 and st.json()["remote"] is True  # counted as a remote device, not the PC
        assert web.get("/api/version").status_code == 200


def test_pc_only_actions_stay_on_the_pc(env, sheet, odoo):
    app = _app(env, sheet, odoo)
    with _pc(app) as pc:
        _enable(pc)
    with _funnel(app) as web:
        _login(web)
        for path in ("/api/admin/shutdown", "/api/auth/disable", "/api/auth/password", "/api/auth/sign-out-all",
                     "/api/google/disconnect"):
            assert web.post(path, json={"current_password": PASSWORD}, headers=H).status_code == 403, path


def test_wrong_passwords_lock_the_outside_device_not_the_pc(env, sheet, odoo):
    app = _app(env, sheet, odoo)
    with _pc(app) as pc:
        _enable(pc)
    with _funnel(app) as web:
        for _ in range(5):
            _login(web, password="wrong-wrong")
        assert "locked" in _login(web).headers["location"]
    with _funnel(app, ip="198.51.100.9") as other:
        assert "locked" not in _login(other).headers["location"]
    with _pc(app) as pc:
        assert "locked" not in _login(pc).headers["location"]


def test_header_alone_from_the_pc_is_treated_as_outside(env, sheet, odoo):
    app = _app(env, sheet, odoo)
    with _pc(app) as pc:
        _enable(pc)
    with TestClient(app, client=PC, base_url="http://127.0.0.1:8765", headers={"Tailscale-Funnel-Request": "?1"}) as tc:
        _login(tc)
        assert tc.post("/api/admin/shutdown", headers=H).status_code == 403
