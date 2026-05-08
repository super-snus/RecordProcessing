from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from html import escape

from .config import AppConfig
from .storage import Booking, BlockedDay, Storage


def format_booking_status(booking: Booking) -> str:
    if booking.status == "canceled":
        return f"Отменена: {booking.cancel_reason or 'без причины'}"
    return "Подтверждена"


def render_layout(title: str, body: str, username: str | None) -> str:
    nav = (
        "<div class='topbar'>"
        "<div class='topbar-left'>"
        f"<span>Вход: <strong>{escape(username or 'гость')}</strong></span>"
        "<a href='/'>Заявки</a>"
        "<a href='/blocked'>Особые дни</a>"
        "<a href='/logout'>Выход</a>"
        "</div>"
        "<div class='topbar-right'>"
        "<button type='button' class='theme-toggle' data-theme-toggle aria-pressed='false'>Тёмная тема</button>"
        "</div>"
        "</div>"
        if username
        else (
            "<div class='topbar'>"
            "<div class='topbar-left'><span>Админ-панель</span></div>"
            "<div class='topbar-right'>"
            "<button type='button' class='theme-toggle' data-theme-toggle aria-pressed='false'>Тёмная тема</button>"
            "</div>"
            "</div>"
        )
    )
    return f"""
    <!doctype html>
    <html lang="ru">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{escape(title)}</title>
      <script>
        (function() {{
          function getCookie(name) {{
            return document.cookie.split('; ').reduce((found, part) => {{
              if (found) return found;
              const index = part.indexOf('=');
              if (index === -1) return null;
              const key = decodeURIComponent(part.slice(0, index));
              return key === name ? decodeURIComponent(part.slice(index + 1)) : null;
            }}, null);
          }}
          const savedTheme = getCookie('admin_theme');
          document.documentElement.dataset.theme = savedTheme === 'dark' ? 'dark' : 'light';
        }})();
      </script>
      <style>
        :root {{
          --bg: #f5f5f7;
          --bg-glow-1: rgba(10,132,255,.07);
          --bg-glow-2: rgba(0,102,204,.05);
          --surface: rgba(255, 255, 255, .92);
          --surface-strong: #ffffff;
          --surface-soft: rgba(255,255,255,.72);
          --surface-faint: rgba(255,255,255,.84);
          --control-bg: rgba(255,255,255,.92);
          --tile-bg: rgba(17,24,39,.03);
          --text: #111827;
          --muted: #6b7280;
          --accent: #0a84ff;
          --accent-2: #0066cc;
          --ok: #16a34a;
          --danger: #dc2626;
          --line: #e5e7eb;
          --line-strong: #d1d5db;
          --shadow: 0 10px 30px rgba(17, 24, 39, .06);
        }}
        html[data-theme='dark'] {{
          --bg: #0b1220;
          --bg-glow-1: rgba(10,132,255,.12);
          --bg-glow-2: rgba(88,150,255,.08);
          --surface: rgba(17, 24, 39, .88);
          --surface-strong: rgba(17, 24, 39, .96);
          --surface-soft: rgba(17, 24, 39, .70);
          --surface-faint: rgba(17, 24, 39, .80);
          --control-bg: rgba(15,23,42,.90);
          --tile-bg: rgba(255,255,255,.04);
          --text: #f3f4f6;
          --muted: #9ca3af;
          --accent: #4da3ff;
          --accent-2: #7bb7ff;
          --ok: #22c55e;
          --danger: #f87171;
          --line: rgba(255,255,255,.10);
          --line-strong: rgba(255,255,255,.16);
          --shadow: 0 16px 32px rgba(0, 0, 0, .26);
        }}
        body {{
          margin: 0;
          font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background:
            radial-gradient(circle at top left, var(--bg-glow-1), transparent 35%),
            radial-gradient(circle at top right, var(--bg-glow-2), transparent 32%),
            var(--bg);
          color: var(--text);
          min-height: 100vh;
          transition: background .2s ease, color .2s ease;
        }}
        .wrap {{
          width: min(100%, 1440px);
          margin: 0 auto;
          padding: 12px clamp(10px, 1.4vw, 16px) 18px;
        }}
        .topbar, .card, .grid, input, textarea, select, button {{ box-sizing: border-box; }}
        .topbar {{
          margin: 0 0 10px;
          padding: 4px 1px 0;
          color: var(--muted);
          display: flex;
          flex-wrap: wrap;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
          font-size: 14px;
        }}
        .topbar-left, .topbar-right {{
          display: flex;
          align-items: center;
          gap: 10px;
          flex-wrap: wrap;
        }}
        .topbar a {{
          color: var(--text);
          text-decoration: none;
          margin-right: 8px;
          padding: 6px 10px;
          border-radius: 999px;
          background: var(--surface-soft);
          border: 1px solid var(--line);
        }}
        .topbar a:hover {{ border-color: var(--line-strong); background: var(--surface-strong); }}
        .theme-toggle {{
          display: inline-flex;
          align-items: center;
          gap: 8px;
          padding: 6px 10px;
          border-radius: 999px;
          border: 1px solid var(--line);
          background: var(--surface-soft);
          color: var(--text);
          box-shadow: none;
          font-weight: 500;
        }}
        .theme-toggle:hover {{ transform: translateY(-1px); }}
        .content {{ padding: 0; }}
        h1, h2, h3, p {{ margin-top: 0; }}
        h1 {{
          margin-bottom: 8px;
          font-size: clamp(28px, 3vw, 38px);
          letter-spacing: -0.03em;
        }}
        h2 {{ font-size: clamp(22px, 2.3vw, 28px); }}
        h3 {{ font-size: 18px; }}
        .hero {{
          padding: 14px 16px;
          border: 1px solid var(--line);
          border-radius: 20px;
          background: var(--surface);
          backdrop-filter: blur(16px);
          box-shadow: var(--shadow);
          margin-bottom: 12px;
        }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; align-items: start; }}
        .card {{
          background: var(--surface);
          border: 1px solid var(--line);
          border-radius: 20px;
          padding: 14px 16px;
          box-shadow: var(--shadow);
        }}
        .table-shell {{ padding: 0; overflow: hidden; }}
        table {{
          width: 100%;
          border-collapse: separate;
          border-spacing: 0;
        }}
        th, td {{
          text-align: left;
          padding: 9px 10px;
          border-bottom: 1px solid var(--line);
          vertical-align: top;
        }}
        th {{
          color: var(--muted);
          font-size: 12px;
          letter-spacing: .04em;
          text-transform: uppercase;
          background: var(--tile-bg);
        }}
        tr:hover td {{ background: rgba(10,132,255,.04); }}
        .badge {{
          padding: 5px 10px;
          border-radius: 999px;
          font-size: 12px;
          display: inline-flex;
          align-items: center;
          gap: 6px;
          white-space: nowrap;
        }}
        .badge.ok {{ background: rgba(22,163,74,.10); color: var(--ok); }}
        .badge.bad {{ background: rgba(220,38,38,.10); color: var(--danger); }}
        .badge.neutral {{ background: rgba(107,114,128,.10); color: var(--muted); }}
        .row {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: end; }}
        label {{ display: block; color: var(--muted); font-size: 13px; margin-bottom: 6px; }}
        input, textarea, select {{
          width: 100%;
          padding: 8px 11px;
          border-radius: 12px;
          border: 1px solid var(--line-strong);
          background: var(--control-bg);
          color: var(--text);
          outline: none;
          transition: border-color .18s ease, box-shadow .18s ease, transform .18s ease;
        }}
        input:focus, textarea:focus, select:focus {{
          border-color: rgba(10,132,255,.8);
          box-shadow: 0 0 0 4px rgba(10,132,255,.10);
        }}
        button {{
          border: 0;
          padding: 8px 12px;
          border-radius: 12px;
          background: var(--accent);
          color: white;
          cursor: pointer;
          font-weight: 600;
          transition: transform .18s ease, opacity .18s ease, box-shadow .18s ease;
          box-shadow: 0 8px 18px rgba(10,132,255,.18);
        }}
        button:hover {{ transform: translateY(-1px); }}
        button:active {{ transform: translateY(0); opacity: .95; }}
        button.secondary {{
          background: var(--surface-strong);
          color: var(--text);
          border: 1px solid var(--line-strong);
          box-shadow: none;
        }}
        .button-link {{
          display: inline-flex;
          align-items: center;
          justify-content: center;
          text-decoration: none;
          padding: 8px 12px;
          border-radius: 12px;
          font-weight: 600;
        }}
        .button-link.secondary {{
          background: var(--surface-strong);
          color: var(--text);
          border: 1px solid var(--line-strong);
        }}
        .muted {{ color: var(--muted); }}
        .small {{ font-size: 13px; }}
        .stack > * + * {{ margin-top: 12px; }}
        .split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
        @media (max-width: 720px) {{ .split {{ grid-template-columns: 1fr; }} }}
        .month {{ font-family: inherit; letter-spacing: -0.02em; margin: 0; }}
        .calendar {{
          display: grid;
          grid-template-columns: repeat(7, minmax(0, 1fr));
          gap: 6px;
        }}
        .day, .dow {{
          text-align: center;
          padding: 8px 0;
          border-radius: 12px;
          background: var(--tile-bg);
          border: 1px solid transparent;
          min-height: 28px;
        }}
        .dow {{ font-size: 12px; color: var(--muted); }}
        .day a {{ color: var(--text); text-decoration: none; display: block; font-weight: 500; }}
        .day.empty {{ background: transparent; border-color: transparent; }}
        .day.blocked {{ opacity: .42; }}
        .hidden {{ display: none !important; }}
        .chips {{
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
          gap: 6px;
        }}
        .chip {{
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 8px;
          padding: 8px 12px;
          border-radius: 999px;
          border: 1px solid var(--line-strong);
          background: var(--surface-soft);
          color: var(--text);
          cursor: pointer;
          user-select: none;
          transition: background .18s ease, border-color .18s ease, transform .18s ease;
        }}
        .chip:hover {{ transform: translateY(-1px); }}
        .chip input {{
          width: auto;
          margin: 0;
          accent-color: var(--accent);
        }}
        .chip.active {{
          background: rgba(10,132,255,.10);
          border-color: rgba(10,132,255,.35);
          color: var(--accent-2);
        }}
        details {{
          border: 1px solid var(--line);
          border-radius: 14px;
          padding: 8px 10px;
          background: var(--surface-soft);
        }}
        summary {{
          cursor: pointer;
          list-style: none;
        }}
        summary::-webkit-details-marker {{
          display: none;
        }}
        .section-head {{
          display: flex;
          justify-content: space-between;
          align-items: baseline;
          gap: 12px;
          margin-bottom: 12px;
        }}
        .section-head h3, .section-head h2 {{
          margin: 0;
          letter-spacing: -0.02em;
        }}
        .section-note {{
          color: var(--muted);
          font-size: 13px;
        }}
        .table-actions {{
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          align-items: center;
        }}
        .table-wrap {{
          overflow: auto;
          border-radius: 16px;
          border: 1px solid var(--line);
          background: var(--surface-faint);
        }}
        .table-wrap table {{
          min-width: 100%;
        }}
        .table-wrap td:last-child, .table-wrap th:last-child {{
          white-space: nowrap;
        }}
        .special-grid {{
          display: grid;
          grid-template-columns: minmax(0, 0.95fr) minmax(320px, 1.05fr);
          gap: 12px;
          align-items: start;
        }}
        @media (max-width: 980px) {{
          .special-grid {{ grid-template-columns: 1fr; }}
        }}
        .special-list {{
          display: grid;
          gap: 8px;
        }}
        .special-card {{
          display: block;
          text-decoration: none;
          color: var(--text);
          border: 1px solid var(--line);
          border-radius: 16px;
          padding: 10px 12px;
          background: var(--surface-soft);
          box-shadow: none;
          transition: transform .18s ease, border-color .18s ease, background .18s ease;
        }}
        .special-card:hover {{
          transform: translateY(-1px);
          background: var(--surface-strong);
          border-color: var(--line-strong);
        }}
        .special-card.selected {{
          border-color: rgba(10,132,255,.38);
          background: rgba(10,132,255,.07);
        }}
        .special-card-top {{
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
        }}
        .special-card-sub {{
          margin-top: 6px;
          color: var(--muted);
          font-size: 13px;
          line-height: 1.35;
        }}
        .special-card-meta {{
          margin-top: 6px;
          display: flex;
          justify-content: space-between;
          gap: 10px;
          flex-wrap: wrap;
          color: var(--muted);
          font-size: 12px;
        }}
      </style>
    </head>
    <body>
      <div class="wrap">
        {nav}
        <div class="content">{body}</div>
      </div>
      <script>
        (function() {{
          const root = document.documentElement;
          const ruleType = document.querySelector('[name="rule_type"]');
          const scope = document.querySelector('[name="scope"]');
          const repeatWrap = document.querySelector('[data-field="repeat"]');
          const limitWrap = document.querySelector('[data-field="limit"]');
          const weekdayWrap = document.querySelector('[data-field="weekdays"]');
          const windowWrap = document.querySelector('[data-field="window"]');
          const weekdayInputs = Array.from(document.querySelectorAll('[data-weekday-input]'));
          const weekdaysField = document.querySelector('[name="weekdays"]');
          const themeToggle = document.querySelector('[data-theme-toggle]');

          function getCookie(name) {{
            return document.cookie.split('; ').reduce((found, part) => {{
              if (found) return found;
              const index = part.indexOf('=');
              if (index === -1) return null;
              const key = decodeURIComponent(part.slice(0, index));
              return key === name ? decodeURIComponent(part.slice(index + 1)) : null;
            }}, null);
          }}

          function applyTheme(theme) {{
            root.dataset.theme = theme;
            document.cookie = `admin_theme=${{theme}}; Max-Age=31536000; Path=/; SameSite=Lax`;
            if (themeToggle) {{
              themeToggle.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
              themeToggle.textContent = theme === 'dark' ? 'Светлая тема' : 'Тёмная тема';
            }}
          }}

          function toggle() {{
            if (!ruleType || !scope) return;
            const isWindow = ruleType.value === 'window';
            const isWeekday = scope.value === 'weekday';
            if (windowWrap) windowWrap.classList.toggle('hidden', !isWindow);
            if (weekdayWrap) weekdayWrap.classList.toggle('hidden', !isWeekday);
            if (limitWrap) limitWrap.classList.toggle('hidden', !isWindow);
            if (repeatWrap) repeatWrap.classList.toggle('hidden', isWeekday || isWindow);
          }}

          function syncWeekdays() {{
            if (!weekdaysField || !weekdayInputs.length) return;
            const selected = weekdayInputs
              .filter(input => input.checked)
              .map(input => input.value);
            weekdaysField.value = selected.join(',');
            weekdayInputs.forEach(input => {{
              input.closest('.chip')?.classList.toggle('active', input.checked);
            }});
          }}

          if (ruleType) ruleType.addEventListener('change', toggle);
          if (scope) scope.addEventListener('change', toggle);
          weekdayInputs.forEach(input => input.addEventListener('change', syncWeekdays));
          if (themeToggle) {{
            themeToggle.addEventListener('click', () => {{
              const current = root.dataset.theme === 'dark' ? 'dark' : 'light';
              applyTheme(current === 'dark' ? 'light' : 'dark');
            }});
          }}
          toggle();
          syncWeekdays();
          applyTheme(getCookie('admin_theme') === 'dark' ? 'dark' : 'light');
        }})();
      </script>
    </body>
    </html>
    """


def render_login(config: AppConfig) -> str:
    body = """
    <div class="hero">
      <h1>Вход в админ-панель</h1>
      <p class="muted">Введите учетные данные из конфигурации.</p>
      <form method="post" action="/login" class="stack" style="max-width:360px;">
        <div>
          <label>Логин</label>
          <input name="username" autocomplete="username">
        </div>
        <div>
          <label>Пароль</label>
          <input name="password" type="password" autocomplete="current-password">
        </div>
        <button type="submit">Войти</button>
      </form>
    </div>
    """
    return render_layout("Вход", body, None)


def month_calendar(config: AppConfig, year: int, month: int, blocked: set[str]) -> str:
    cal = calendar.Calendar(firstweekday=0)
    weeks = cal.monthdayscalendar(year, month)
    dows = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    header = "".join(f"<div class='dow'>{x}</div>" for x in dows)
    cells = [header]
    for week in weeks:
        for day in week:
            if day == 0:
                cells.append("<div class='day empty'></div>")
                continue
            iso = f"{year:04d}-{month:02d}-{day:02d}"
            classes = ["day"]
            if iso in blocked:
                classes.append("blocked")
            if iso not in blocked:
                label = f"<a href='/?date={iso}'>{day}</a>"
            else:
                label = str(day)
            cells.append(f"<div class='{' '.join(classes)}'>{label}</div>")
    nav_prev_month = month - 1 if month > 1 else 12
    nav_prev_year = year if month > 1 else year - 1
    nav_next_month = month + 1 if month < 12 else 1
    nav_next_year = year if month < 12 else year + 1
    return f"""
    <div class="card">
      <div class="row" style="justify-content:space-between;">
        <h2 class="month">{calendar.month_name[month]} {year}</h2>
        <div class="row">
          <a href="/?year={nav_prev_year}&month={nav_prev_month}"><button class="secondary" type="button">Назад</button></a>
          <a href="/?year={nav_next_year}&month={nav_next_month}"><button class="secondary" type="button">Вперед</button></a>
        </div>
      </div>
      <div class="calendar">
        {''.join(cells)}
      </div>
    </div>
    """


def special_day_kind_label(item: BlockedDay) -> str:
    if item.rule_type == "window":
        return "Окно записи"
    return "Закрыт весь день"


def special_day_scope_label(item: BlockedDay) -> str:
    if item.scope == "weekday":
        weekdays = [int(x) for x in item.weekdays.split(",") if x.strip().isdigit()]
        if not weekdays:
            return "Дни недели"
        return ", ".join(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"][w] for w in weekdays)
    return "Конкретная дата"


def special_day_window_label(item: BlockedDay, config: AppConfig) -> str:
    if item.rule_type != "window":
        return "Все часы"
    start_time = item.start_time or config.business.working_hours.start
    end_time = item.end_time or config.business.working_hours.end
    return f"{start_time} - {end_time}"


def special_day_limit_label(item: BlockedDay) -> str:
    return "Без лимита" if not item.max_bookings else str(item.max_bookings)


def special_day_short_summary(item: BlockedDay, config: AppConfig) -> str:
    parts: list[str] = [special_day_kind_label(item), special_day_scope_label(item)]
    window = special_day_window_label(item, config)
    if item.rule_type == "window":
        parts.append(window)
    if item.max_bookings:
        parts.append(f"Лимит {item.max_bookings}")
    if item.repeat_mode != "once":
        repeat_label = {
            "week": f"каждые {max(1, int(item.repeat_every or 1))} нед.",
            "month": f"каждые {max(1, int(item.repeat_every or 1))} мес.",
            "days": f"каждые {max(1, int(item.repeat_every or 1))} дн.",
        }.get(item.repeat_mode, "")
        if repeat_label:
            parts.append(repeat_label)
    return " · ".join(parts)


def render_special_day_editor(
    config: AppConfig,
    item: BlockedDay | None,
    mode: str,
) -> str:
    is_edit = item is not None and mode != "create"
    title = "Редактировать правило" if is_edit else "Создать правило"
    submit = "Сохранить изменения" if is_edit else "Создать правило"
    hidden_id = f'<input type="hidden" name="block_id" value="{item.id}">' if is_edit else ""
    block_date = escape(item.block_date) if item else ""
    reason = escape(item.reason or "") if item else ""
    rule_type = item.rule_type if item else "all_day"
    scope = item.scope if item else "date"
    weekdays = {x.strip() for x in item.weekdays.split(",")} if item else set()
    start_time = escape(item.start_time or "") if item else ""
    end_time = escape(item.end_time or "") if item else ""
    max_bookings = item.max_bookings if item else 0
    repeat_mode = item.repeat_mode if item else "once"
    repeat_every = item.repeat_every if item else 1
    active_selected = "selected" if not item or item.active else ""
    inactive_selected = "selected" if item and not item.active else ""
    weekdays_bits = []
    for value, label in [("0", "Пн"), ("1", "Вт"), ("2", "Ср"), ("3", "Чт"), ("4", "Пт"), ("5", "Сб"), ("6", "Вс")]:
        checked = "checked" if value in weekdays else ""
        weekdays_bits.append(
            f'<label class="chip"><input data-weekday-input type="checkbox" value="{value}" {checked}>{label}</label>'
        )
    weekday_hint = "Выбирай только если правило для дней недели."
    if is_edit:
        section_note = f"Правило #{item.id} · выбери создание, чтобы начать с чистого листа"
    else:
        section_note = "Окно будет активно только после выбора правила в списке или при создании нового."
    return f"""
    <div class="card stack">
      <div class="section-head">
        <h3>{title}</h3>
        <div class="section-note">{section_note}</div>
      </div>
      <form method="post" action="/blocked/save" class="stack">
        {hidden_id}
        <div>
          <label>Название правила</label>
          <input name="reason" value="{reason}" placeholder="Например: Пн после 14:00">
        </div>
        <div class="split">
          <div>
            <label>Дата старта</label>
            <input type="date" name="block_date" value="{block_date}" required>
          </div>
          <div>
            <label>Активность</label>
            <select name="active">
              <option value="1" {active_selected}>Активно</option>
              <option value="0" {inactive_selected}>Выключено</option>
            </select>
          </div>
        </div>
        <div class="split">
          <div>
            <label>Что нужно сделать</label>
            <select name="rule_type">
              <option value="all_day" {"selected" if rule_type == "all_day" else ""}>Закрыть весь день</option>
              <option value="window" {"selected" if rule_type == "window" else ""}>Ограничить по времени</option>
            </select>
          </div>
          <div>
            <label>К чему применить</label>
            <select name="scope">
              <option value="date" {"selected" if scope == "date" else ""}>К конкретной дате</option>
              <option value="weekday" {"selected" if scope == "weekday" else ""}>К дням недели</option>
            </select>
          </div>
        </div>
        <div data-field="weekdays">
          <label>Дни недели</label>
          <input type="hidden" name="weekdays" value="{escape(item.weekdays) if item else ''}">
          <div class="chips">
            {''.join(weekdays_bits)}
          </div>
          <div class="muted small" style="margin-top:6px;">{weekday_hint}</div>
        </div>
        <div data-field="window">
          <div class="split">
            <div>
              <label>С какого времени</label>
              <input type="time" name="start_time" value="{start_time}">
            </div>
            <div>
              <label>До какого времени</label>
              <input type="time" name="end_time" value="{end_time}">
            </div>
          </div>
        </div>
        <div data-field="limit">
          <label>Лимит записей для правила</label>
          <input type="number" name="max_bookings" min="0" value="{max_bookings}">
          <div class="muted small">0 = использовать общий лимит из конфига.</div>
        </div>
        <details data-field="repeat">
          <summary class="muted small">Повтор правила</summary>
          <div class="stack" style="margin-top:10px;">
            <div class="split">
              <div>
                <label>Повторять</label>
                <select name="repeat_mode">
                  <option value="once" {"selected" if repeat_mode == "once" else ""}>Не повторять</option>
                  <option value="week" {"selected" if repeat_mode == "week" else ""}>Раз в неделю</option>
                  <option value="month" {"selected" if repeat_mode == "month" else ""}>Раз в месяц</option>
                  <option value="days" {"selected" if repeat_mode == "days" else ""}>Свое число дней</option>
                </select>
              </div>
              <div>
                <label>Каждые</label>
                <input type="number" name="repeat_every" min="1" value="{repeat_every}">
              </div>
            </div>
          </div>
        </details>
        <button type="submit">{submit}</button>
      </form>
    </div>
    """


def render_special_day_list(items: list[BlockedDay], config: AppConfig, selected_id: int | None) -> str:
    if not items:
        return "<div class='muted small'>Пока нет особых дней.</div>"
    cards = []
    for item in items:
        active_badge = "<span class='badge ok'>Активно</span>" if item.active else "<span class='badge bad'>Выключено</span>"
        selected_class = " selected" if selected_id == item.id else ""
        cards.append(
            f"""
            <a class="special-card{selected_class}" href="/blocked?rule={item.id}">
              <div class="special-card-top">
                <strong>{escape(item.reason or 'Без названия')}</strong>
                {active_badge}
              </div>
              <div class="special-card-sub">{escape(special_day_short_summary(item, config))}</div>
              <div class="special-card-meta">
                <span>{escape(item.block_date)}</span>
                <span>Лимит: {escape(special_day_limit_label(item))}</span>
              </div>
            </a>
            """
        )
    return f"<div class='special-list'>{''.join(cards)}</div>"


def next_special_day_date(item: BlockedDay, today: date) -> date | None:
    try:
        start = datetime.strptime(item.block_date, "%Y-%m-%d").date()
    except ValueError:
        return None
    if item.scope == "weekday":
        weekdays = [int(x) for x in item.weekdays.split(",") if x.strip().isdigit()]
        if not weekdays:
            return None
        candidates: list[date] = []
        for weekday in weekdays:
            delta = (weekday - today.weekday()) % 7
            candidate = today + timedelta(days=delta)
            if candidate < start:
                candidate += timedelta(days=7)
            candidates.append(candidate)
        return min(candidates) if candidates else None
    if today <= start:
        return start
    if item.repeat_mode == "once":
        return None
    if item.repeat_mode == "days":
        step = max(1, int(item.repeat_every or 1))
        delta_days = (today - start).days
        remainder = delta_days % step
        return today if remainder == 0 else today + timedelta(days=step - remainder)
    if item.repeat_mode == "week":
        step = max(1, int(item.repeat_every or 1)) * 7
        delta_days = (today - start).days
        remainder = delta_days % step
        return today if remainder == 0 else today + timedelta(days=step - remainder)
    if item.repeat_mode == "month":
        month_delta = (today.year - start.year) * 12 + (today.month - start.month)
        if month_delta < 0:
            return start
        if today.day == start.day and month_delta % max(1, int(item.repeat_every or 1)) == 0:
            return today
        year = today.year
        month = today.month
        for _ in range(24):
            month += 1
            if month > 12:
                month = 1
                year += 1
            try:
                candidate = date(year, month, start.day)
            except ValueError:
                continue
            if candidate >= today and ((candidate.year - start.year) * 12 + (candidate.month - start.month)) % max(1, int(item.repeat_every or 1)) == 0:
                return candidate
        return None
    return start if today <= start else None


def sort_special_days(items: list[BlockedDay], config: AppConfig) -> list[BlockedDay]:
    today = datetime.now(config.timezone).date()

    def key(item: BlockedDay) -> tuple:
        next_date = next_special_day_date(item, today)
        return (
            0 if item.active else 1,
            0 if item.scope == "weekday" else 1,
            next_date or date.max,
            0 if item.rule_type == "window" else 1,
            item.start_time or "99:99",
            item.end_time or "99:99",
            item.id,
        )

    return sorted(items, key=key)


def render_dashboard(
    config: AppConfig,
    storage: Storage,
    bookings: list[Booking],
    blocked_days: list[BlockedDay],
    username: str,
    year: int,
    month: int,
    focus_date: str | None = None,
    selected_block_id: int | None = None,
    create_rule: bool = False,
) -> str:
    blocked_set = set()
    month_days = calendar.monthrange(year, month)[1]
    weekend_setting = config.business.block_weekends
    for day in range(1, month_days + 1):
        iso = f"{year:04d}-{month:02d}-{day:02d}"
        current_day = datetime.strptime(iso, "%Y-%m-%d").date()
        if storage.is_blocked(iso) or (weekend_setting and current_day.weekday() >= 5 and not storage.matching_special_days(iso)):
            blocked_set.add(iso)
    calendar_block = month_calendar(config, year, month, blocked_set)
    filtered_bookings = [booking for booking in bookings if booking.booking_date == focus_date] if focus_date else bookings
    special_days = sort_special_days(blocked_days, config)
    selected_rule = storage.get_blocked_day(selected_block_id) if selected_block_id else None
    global_limit_setting = config.business.max_bookings_per_day
    weekend_text = "запрещены" if weekend_setting else "разрешены"
    global_limit_text = "без ограничения" if global_limit_setting <= 0 else str(global_limit_setting)
    special_list_html = render_special_day_list(special_days, config, selected_rule.id if selected_rule else None)
    special_editor_html = render_special_day_editor(
        config,
        None if create_rule or not selected_rule else selected_rule,
        "create" if create_rule or not selected_rule else "edit",
    )

    booking_rows = []
    for booking in filtered_bookings:
        status_badge = (
            "<span class='badge bad'>Отменена</span>"
            if booking.status == "canceled"
            else "<span class='badge ok'>Подтверждена</span>"
        )
        booking_rows.append(
            f"""
            <tr>
              <td>#{booking.id}</td>
              <td>{escape(booking.booking_date)} {escape(booking.booking_time)}</td>
              <td>{escape(booking.client_name)}<br><span class='muted small'>{escape(booking.client_phone)}</span></td>
              <td>{escape(booking.client_username or '-')}</td>
              <td>{status_badge}<br><span class='muted small'>{escape(format_booking_status(booking))}</span></td>
              <td>{escape(booking.note or '')}</td>
              <td><a href="/bookings/{booking.id}"><button class="secondary" type="button">Открыть</button></a></td>
            </tr>
            """
        )

    body = f"""
    <div class="hero">
      <div class="section-head">
        <h1>Панель управления</h1>
        <div class="section-note">Управление записями и правилами</div>
      </div>
      <p class="small muted">
        Рабочие часы: {escape(config.business.working_hours.start)} - {escape(config.business.working_hours.end)}
        | Интервал: {config.business.working_hours.interval_minutes} мин
        | Напоминания: {'включены' if config.reminders.enabled else 'выключены'}
        | Выходные: {weekend_text}
        | Лимит записей в день: {global_limit_text}
      </p>
    </div>
    <div class="grid">
      <div>{calendar_block}</div>
    </div>
    <div class="special-grid" style="margin-top:12px;">
      <div class="card stack">
        <div class="section-head" style="padding:20px 22px 0;">
          <h3>Особые дни</h3>
          <div class="section-note">Список правил</div>
        </div>
        <div class="muted small">Нажми на правило, чтобы открыть его в редакторе справа.</div>
        {special_list_html}
        <div class="row" style="justify-content:flex-end; margin-top:4px;">
          <a href="/blocked?new=1" class="button-link secondary">Создать правило</a>
        </div>
      </div>
      {special_editor_html}
    </div>
    <div class="card table-shell" style="margin-top:12px;">
      <div class="section-head" style="padding:16px 18px 0;">
        <h3>Записи</h3>
        <div class="section-note">
          Для переноса или отмены откройте действие напротив нужной записи.
          {f'Фильтр по дате: <strong>{escape(focus_date)}</strong>' if focus_date else ''}
        </div>
      </div>
      <div class="table-wrap" style="margin:12px 18px 16px;">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Дата</th>
              <th>Клиент</th>
              <th>Telegram</th>
              <th>Статус</th>
              <th>Комментарий</th>
              <th>Действие</th>
            </tr>
          </thead>
          <tbody>
            {''.join(booking_rows) or '<tr><td colspan="7" class="muted">Пока нет записей</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
    """
    return render_layout("Панель управления", body, username)


def render_booking_actions(booking: Booking) -> str:
    body = f"""
    <div class="card">
      <h2>Запись #{booking.id}</h2>
      <p class="muted">Состояние: {escape(booking.status)}</p>
      <p>{escape(booking.client_name)} | {escape(booking.client_phone)} | {escape(booking.booking_date)} {escape(booking.booking_time)}</p>
      <div class="split">
        <form method="post" action="/bookings/{booking.id}/reschedule" class="stack">
          <div>
            <label>Новая дата</label>
            <input type="date" name="booking_date" required>
          </div>
          <div>
            <label>Новое время</label>
            <input type="time" name="booking_time" required>
          </div>
          <button type="submit">Перенести</button>
        </form>
        <form method="post" action="/bookings/{booking.id}/cancel" class="stack">
          <div>
            <label>Причина отмены</label>
            <textarea name="reason" rows="4" required></textarea>
          </div>
          <button type="submit">Отменить</button>
        </form>
      </div>
    </div>
    """
    return render_layout(f"Запись #{booking.id}", body, "admin")
