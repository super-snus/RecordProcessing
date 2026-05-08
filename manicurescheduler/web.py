from __future__ import annotations

from datetime import datetime
from http import cookies
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .config import AppConfig
from .storage import Storage
from .ui import render_booking_actions, render_dashboard, render_login


class AdminWebApp:
    def __init__(self, config: AppConfig, storage: Storage):
        self.config = config
        self.storage = storage
        self.sessions: dict[str, str] = {}

    def issue_session(self, username: str) -> str:
        import secrets

        token = secrets.token_urlsafe(32)
        self.sessions[token] = username
        return token

    def get_username(self, handler: BaseHTTPRequestHandler) -> str | None:
        raw_cookie = handler.headers.get("Cookie")
        if not raw_cookie:
            return None
        jar = cookies.SimpleCookie()
        jar.load(raw_cookie)
        token = jar.get("session_id")
        if not token:
            return None
        return self.sessions.get(token.value)

    def redirect(self, handler: BaseHTTPRequestHandler, location: str) -> None:
        handler.send_response(302)
        handler.send_header("Location", location)
        handler.end_headers()

    def read_form(self, handler: BaseHTTPRequestHandler) -> dict[str, str]:
        length = int(handler.headers.get("Content-Length", "0"))
        body = handler.rfile.read(length).decode("utf-8") if length else ""
        data = parse_qs(body, keep_blank_values=True)
        result: dict[str, str] = {}
        for key, values in data.items():
            if key == "weekdays":
                result[key] = ",".join(value for value in values if value)
            else:
                result[key] = values[0] if values else ""
        return result

    def serve(self, host: str, port: int) -> None:
        app = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args) -> None:  # noqa: A003
                return

            def do_GET(self):  # noqa: N802
                username = app.get_username(self)
                parsed = urlparse(self.path)
                if parsed.path == "/login":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(render_login(app.config).encode("utf-8"))
                    return
                if parsed.path == "/logout":
                    token = None
                    raw_cookie = self.headers.get("Cookie")
                    if raw_cookie:
                        jar = cookies.SimpleCookie()
                        jar.load(raw_cookie)
                        value = jar.get("session_id")
                        if value:
                            token = value.value
                    if token and token in app.sessions:
                        del app.sessions[token]
                    self.send_response(302)
                    self.send_header("Set-Cookie", "session_id=; expires=Thu, 01 Jan 1970 00:00:00 GMT; Path=/")
                    self.send_header("Location", "/login")
                    self.end_headers()
                    return
                if not username:
                    app.redirect(self, "/login")
                    return
                query = parse_qs(parsed.query)
                if parsed.path == "/":
                    focus_date = query.get("date", [None])[0]
                    if focus_date:
                        focus_dt = datetime.strptime(focus_date, "%Y-%m-%d")
                        year, month = focus_dt.year, focus_dt.month
                    else:
                        year = int(query.get("year", [datetime.now(app.config.timezone).year])[0])
                        month = int(query.get("month", [datetime.now(app.config.timezone).month])[0])
                    html = render_dashboard(
                        app.config,
                        app.storage,
                        app.storage.list_bookings(),
                        app.storage.list_blocked_days(),
                        username,
                        year,
                        month,
                        focus_date=focus_date,
                    )
                elif parsed.path == "/blocked":
                    selected_block_id = None
                    create_rule = query.get("new", ["0"])[0] == "1"
                    rule_value = query.get("rule", [None])[0]
                    if rule_value and rule_value.isdigit():
                        selected_block_id = int(rule_value)
                    html = render_dashboard(
                        app.config,
                        app.storage,
                        app.storage.list_bookings(),
                        app.storage.list_blocked_days(),
                        username,
                        datetime.now(app.config.timezone).year,
                        datetime.now(app.config.timezone).month,
                        selected_block_id=selected_block_id,
                        create_rule=create_rule,
                    )
                elif parsed.path.startswith("/bookings/") and parsed.path.count("/") == 2:
                    booking_id = int(parsed.path.rsplit("/", 1)[-1])
                    booking = app.storage.get_booking(booking_id)
                    html = render_booking_actions(booking) if booking else "Not found"
                else:
                    self.send_response(404)
                    self.end_headers()
                    self.wfile.write(b"Not found")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html.encode("utf-8"))

            def do_POST(self):  # noqa: N802
                username = app.get_username(self)
                parsed = urlparse(self.path)
                if parsed.path == "/login":
                    form = app.read_form(self)
                    if (
                        form.get("username") == app.config.admin.username
                        and form.get("password") == app.config.admin.password
                    ):
                        token = app.issue_session(form["username"])
                        self.send_response(302)
                        self.send_header("Set-Cookie", f"session_id={token}; HttpOnly; Path=/")
                        self.send_header("Location", "/")
                        self.end_headers()
                        return
                    self.send_response(302)
                    self.send_header("Location", "/login")
                    self.end_headers()
                    return
                if not username:
                    app.redirect(self, "/login")
                    return
                form = app.read_form(self)
                if parsed.path in {"/blocked/add", "/blocked/save"}:
                    scope = form.get("scope", "date")
                    weekdays = form.get("weekdays", "")
                    if scope == "weekday" and not weekdays:
                        weekday_index = datetime.strptime(form.get("block_date", ""), "%Y-%m-%d").weekday()
                        weekdays = str(weekday_index)
                    repeat_mode = form.get("repeat_mode", "once")
                    repeat_every = int(form.get("repeat_every", "1") or "1")
                    block_id = int(form.get("block_id", "0") or "0") or None
                    saved_id = app.storage.block_day(
                        form.get("block_date", ""),
                        form.get("reason") or None,
                        rule_type=form.get("rule_type", "all_day"),
                        scope=scope,
                        weekdays=weekdays,
                        start_time=form.get("start_time", ""),
                        end_time=form.get("end_time", ""),
                        max_bookings=int(form.get("max_bookings", "0") or "0"),
                        repeat_mode=repeat_mode,
                        repeat_every=repeat_every,
                        active=int(form.get("active", "1") or "1"),
                        block_id=block_id,
                    )
                    app.redirect(self, f"/blocked?rule={saved_id}")
                    return
                if parsed.path.startswith("/blocked/") and parsed.path.endswith("/delete"):
                    block_id = int(parsed.path.split("/")[2])
                    app.storage.unblock_day(block_id)
                    app.redirect(self, "/")
                    return
                if parsed.path.startswith("/bookings/") and parsed.path.endswith("/reschedule"):
                    booking_id = int(parsed.path.split("/")[2])
                    app.storage.update_booking_datetime(
                        booking_id,
                        form.get("booking_date", ""),
                        form.get("booking_time", ""),
                    )
                    app.storage.confirm_booking(booking_id)
                    app.redirect(self, "/")
                    return
                if parsed.path.startswith("/bookings/") and parsed.path.endswith("/cancel"):
                    booking_id = int(parsed.path.split("/")[2])
                    app.storage.cancel_booking(booking_id, form.get("reason", "Отменено администратором"))
                    app.redirect(self, "/")
                    return
                self.send_response(404)
                self.end_headers()

        server = HTTPServer((host, port), Handler)
        print(f"[web] admin panel: http://{host}:{port}")
        server.serve_forever()
