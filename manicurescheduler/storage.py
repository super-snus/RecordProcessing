from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from .config import AppConfig


@dataclass(slots=True)
class Booking:
    id: int
    tg_id: int
    client_name: str
    client_phone: str
    client_username: str
    booking_date: str
    booking_time: str
    status: str
    cancel_reason: str | None
    note: str | None
    reminder_sent: str
    created_at: str
    updated_at: str


@dataclass(slots=True)
class BlockedDay:
    id: int
    block_date: str
    reason: str | None
    rule_type: str
    scope: str
    weekdays: str
    start_time: str
    end_time: str
    max_bookings: int
    repeat_mode: str
    repeat_every: int
    active: int
    created_at: str


class Storage:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.lock = threading.RLock()
        self.init_db()

    def _execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self.lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def _fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, params).fetchone()

    def _fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def init_db(self) -> None:
        with self.lock:
            self.conn.executescript(
                """
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id INTEGER NOT NULL,
                client_name TEXT NOT NULL,
                client_phone TEXT NOT NULL,
                client_username TEXT NOT NULL DEFAULT '',
                booking_date TEXT NOT NULL,
                booking_time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'confirmed',
                cancel_reason TEXT,
                note TEXT,
                reminder_sent TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS blocked_days (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                block_date TEXT NOT NULL UNIQUE,
                reason TEXT,
                rule_type TEXT NOT NULL DEFAULT 'all_day',
                scope TEXT NOT NULL DEFAULT 'date',
                weekdays TEXT NOT NULL DEFAULT '',
                start_time TEXT NOT NULL DEFAULT '',
                end_time TEXT NOT NULL DEFAULT '',
                max_bookings INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_state (
                tg_id INTEGER PRIMARY KEY,
                state TEXT NOT NULL,
                payload TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reminder_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL,
                minutes_before INTEGER NOT NULL,
                sent_at TEXT NOT NULL,
                UNIQUE(booking_id, minutes_before)
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
            )
            self._ensure_blocked_day_columns()
            self.conn.commit()

    def _ensure_blocked_day_columns(self) -> None:
        columns = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(blocked_days)").fetchall()
        }
        if "rule_type" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN rule_type TEXT NOT NULL DEFAULT 'all_day'"
            )
        if "scope" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN scope TEXT NOT NULL DEFAULT 'date'"
            )
        if "weekdays" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN weekdays TEXT NOT NULL DEFAULT ''"
            )
        if "start_time" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN start_time TEXT NOT NULL DEFAULT ''"
            )
        if "end_time" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN end_time TEXT NOT NULL DEFAULT ''"
            )
        if "max_bookings" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN max_bookings INTEGER NOT NULL DEFAULT 0"
            )
        if "repeat_mode" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN repeat_mode TEXT NOT NULL DEFAULT 'once'"
            )
        if "repeat_every" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN repeat_every INTEGER NOT NULL DEFAULT 1"
            )
        if "active" not in columns:
            self.conn.execute(
                "ALTER TABLE blocked_days ADD COLUMN active INTEGER NOT NULL DEFAULT 1"
            )

    def now_iso(self) -> str:
        return datetime.now().isoformat(timespec="seconds")

    def set_user_state(self, tg_id: int, state: str, payload: dict[str, Any] | None = None) -> None:
        payload = payload or {}
        self._execute(
            """
            INSERT INTO user_state (tg_id, state, payload, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                state=excluded.state,
                payload=excluded.payload,
                updated_at=excluded.updated_at
            """,
            (tg_id, state, json.dumps(payload, ensure_ascii=False), self.now_iso()),
        )

    def get_user_state(self, tg_id: int) -> dict[str, Any] | None:
        row = self._fetchone(
            "SELECT state, payload FROM user_state WHERE tg_id = ?",
            (tg_id,),
        )
        if not row:
            return None
        return {"state": row["state"], "payload": json.loads(row["payload"])}

    def clear_user_state(self, tg_id: int) -> None:
        self._execute("DELETE FROM user_state WHERE tg_id = ?", (tg_id,))

    def set_setting(self, key: str, value: str) -> None:
        self._execute(
            """
            INSERT INTO app_settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """,
            (key, value),
        )

    def get_setting(self, key: str, default: str = "") -> str:
        row = self._fetchone("SELECT value FROM app_settings WHERE key = ?", (key,))
        return str(row["value"]) if row else default

    def get_bool_setting(self, key: str, default: bool = False) -> bool:
        value = self.get_setting(key, "1" if default else "0").strip().lower()
        return value in {"1", "true", "yes", "on"}

    def get_int_setting(self, key: str, default: int = 0) -> int:
        try:
            return int(self.get_setting(key, str(default)).strip() or str(default))
        except ValueError:
            return default

    def add_booking(
        self,
        tg_id: int,
        client_name: str,
        client_phone: str,
        booking_date: str,
        booking_time: str,
        client_username: str = "",
        note: str | None = None,
    ) -> int:
        now = self.now_iso()
        cur = self._execute(
            """
            INSERT INTO bookings (
                tg_id, client_name, client_phone, client_username,
                booking_date, booking_time, status, cancel_reason, note,
                reminder_sent, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'confirmed', NULL, ?, '', ?, ?)
            """,
            (
                tg_id,
                client_name,
                client_phone,
                client_username,
                booking_date,
                booking_time,
                note,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)

    def update_booking_datetime(self, booking_id: int, booking_date: str, booking_time: str) -> None:
        self._execute(
            """
            UPDATE bookings
            SET booking_date = ?, booking_time = ?, updated_at = ?
            WHERE id = ?
            """,
            (booking_date, booking_time, self.now_iso(), booking_id),
        )

    def cancel_booking(self, booking_id: int, reason: str) -> None:
        self._execute(
            """
            UPDATE bookings
            SET status = 'canceled', cancel_reason = ?, updated_at = ?
            WHERE id = ?
            """,
            (reason, self.now_iso(), booking_id),
        )

    def confirm_booking(self, booking_id: int) -> None:
        self._execute(
            """
            UPDATE bookings
            SET status = 'confirmed', cancel_reason = NULL, updated_at = ?
            WHERE id = ?
            """,
            (self.now_iso(), booking_id),
        )

    def get_booking(self, booking_id: int) -> Booking | None:
        row = self._fetchone("SELECT * FROM bookings WHERE id = ?", (booking_id,))
        if not row:
            return None
        return Booking(**dict(row))

    def list_bookings(self, status: str | None = None) -> list[Booking]:
        if status:
            rows = self._fetchall(
                "SELECT * FROM bookings WHERE status = ? ORDER BY booking_date, booking_time, id DESC",
                (status,),
            )
        else:
            rows = self._fetchall("SELECT * FROM bookings ORDER BY booking_date, booking_time, id DESC")
        return [Booking(**dict(row)) for row in rows]

    def list_upcoming_bookings(self, limit: int = 50) -> list[Booking]:
        rows = self._fetchall(
            """
            SELECT * FROM bookings
            WHERE status = 'confirmed'
            ORDER BY booking_date, booking_time
            LIMIT ?
            """,
            (limit,),
        )
        return [Booking(**dict(row)) for row in rows]

    def is_blocked(self, booking_date: str) -> bool:
        target = datetime.strptime(booking_date, "%Y-%m-%d").date()
        for rule in self.list_blocked_days(active_only=True):
            if rule.rule_type == "all_day" and self._blocked_rule_matches(rule, target):
                return True
        return False

    def matching_special_days(self, booking_date: str) -> list[BlockedDay]:
        target = datetime.strptime(booking_date, "%Y-%m-%d").date()
        return [rule for rule in self.list_blocked_days(active_only=True) if self._blocked_rule_matches(rule, target)]

    def count_bookings_on_date(self, booking_date: str) -> int:
        row = self._fetchone(
            """
            SELECT COUNT(*) AS count
            FROM bookings
            WHERE booking_date = ? AND status = 'confirmed'
            """,
            (booking_date,),
        )
        return int(row["count"]) if row else 0

    def max_bookings_for_date(self, booking_date: str, global_limit: int = 0) -> int:
        target = datetime.strptime(booking_date, "%Y-%m-%d").date()
        limits: list[int] = []
        if global_limit > 0:
            limits.append(int(global_limit))

        for rule in self.list_blocked_days(active_only=True):
            if not self._blocked_rule_matches(rule, target):
                continue
            if rule.rule_type == "all_day":
                return 0
            if rule.max_bookings > 0:
                limits.append(int(rule.max_bookings))

        return min(limits) if limits else 0

    def _blocked_rule_matches(self, rule: BlockedDay, target: date) -> bool:
        start = datetime.strptime(rule.block_date, "%Y-%m-%d").date()
        if target < start:
            return False

        if rule.scope == "weekday":
            weekdays = self.parse_weekdays(rule.weekdays)
            return target.weekday() in weekdays

        repeat_mode = rule.repeat_mode or "once"
        repeat_every = max(1, int(rule.repeat_every or 1))

        if repeat_mode == "once":
            return target == start

        if repeat_mode == "days":
            return (target - start).days % repeat_every == 0

        if repeat_mode == "week":
            return (target - start).days % (7 * repeat_every) == 0

        if repeat_mode == "month":
            month_delta = (target.year - start.year) * 12 + (target.month - start.month)
            return month_delta >= 0 and month_delta % repeat_every == 0 and target.day == start.day

        return target == start

    def parse_weekdays(self, weekdays: str) -> list[int]:
        values: list[int] = []
        for item in weekdays.split(","):
            item = item.strip()
            if not item:
                continue
            try:
                values.append(int(item))
            except ValueError:
                continue
        return sorted({value for value in values if 0 <= value <= 6})

    def weekday_label(self, weekday: int) -> str:
        labels = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        return labels[weekday % 7]

    def blocked_window_for_date(self, booking_date: str) -> list[tuple[str, str]]:
        matches = self.matching_special_days(booking_date)
        windows: list[tuple[str, str]] = []
        for rule in matches:
            if rule.rule_type != "window":
                continue
            windows.append((rule.start_time or "", rule.end_time or ""))
        return windows

    def allowed_windows_for_date(self, booking_date: str) -> list[tuple[str, str]]:
        return self.blocked_window_for_date(booking_date)

    def block_day(
        self,
        booking_date: str,
        reason: str | None = None,
        rule_type: str = "all_day",
        scope: str = "date",
        weekdays: str = "",
        start_time: str = "",
        end_time: str = "",
        max_bookings: int = 0,
        repeat_mode: str = "once",
        repeat_every: int = 1,
        active: int = 1,
        block_id: int | None = None,
    ) -> int:
        rule_type = rule_type if rule_type in {"all_day", "window"} else "all_day"
        scope = scope if scope in {"date", "weekday"} else "date"
        repeat_mode = repeat_mode if repeat_mode in {"once", "week", "month", "days"} else "once"
        max_bookings = max(0, int(max_bookings))
        repeat_every = max(1, int(repeat_every))
        existing = self.get_blocked_day(block_id) if block_id else None
        if existing and existing.block_date != booking_date:
            other = self.get_blocked_day_by_date(booking_date)
            if other and other.id != existing.id:
                self._execute("DELETE FROM blocked_days WHERE id = ?", (other.id,))
            cur = self._execute(
                """
                UPDATE blocked_days
                SET block_date = ?, reason = ?, rule_type = ?, scope = ?, weekdays = ?,
                    start_time = ?, end_time = ?, max_bookings = ?, repeat_mode = ?,
                    repeat_every = ?, active = ?
                WHERE id = ?
                """,
                (
                    booking_date,
                    reason,
                    rule_type,
                    scope,
                    weekdays,
                    start_time,
                    end_time,
                    max_bookings,
                    repeat_mode,
                    repeat_every,
                    active,
                    existing.id,
                ),
            )
            return existing.id

        if block_id:
            cur = self._execute(
                """
                UPDATE blocked_days
                SET block_date = ?, reason = ?, rule_type = ?, scope = ?, weekdays = ?,
                    start_time = ?, end_time = ?, max_bookings = ?, repeat_mode = ?,
                    repeat_every = ?, active = ?
                WHERE id = ?
                """,
                (
                    booking_date,
                    reason,
                    rule_type,
                    scope,
                    weekdays,
                    start_time,
                    end_time,
                    max_bookings,
                    repeat_mode,
                    repeat_every,
                    active,
                    block_id,
                ),
            )
            if cur.rowcount:
                return block_id

        cur = self._execute(
            """
            INSERT INTO blocked_days (
                block_date, reason, rule_type, scope, weekdays, start_time, end_time,
                max_bookings, repeat_mode, repeat_every, active, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(block_date) DO UPDATE SET
                reason = excluded.reason,
                rule_type = excluded.rule_type,
                scope = excluded.scope,
                weekdays = excluded.weekdays,
                start_time = excluded.start_time,
                end_time = excluded.end_time,
                max_bookings = excluded.max_bookings,
                repeat_mode = excluded.repeat_mode,
                repeat_every = excluded.repeat_every,
                active = excluded.active
            """,
            (
                booking_date,
                reason,
                rule_type,
                scope,
                weekdays,
                start_time,
                end_time,
                max_bookings,
                repeat_mode,
                repeat_every,
                active,
                self.now_iso(),
            ),
        )
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = self.get_blocked_day_by_date(booking_date)
        return int(row.id) if row else 0

    def get_blocked_day(self, block_id: int) -> BlockedDay | None:
        row = self._fetchone("SELECT * FROM blocked_days WHERE id = ?", (block_id,))
        return BlockedDay(**dict(row)) if row else None

    def get_blocked_day_by_date(self, booking_date: str) -> BlockedDay | None:
        row = self._fetchone("SELECT * FROM blocked_days WHERE block_date = ?", (booking_date,))
        return BlockedDay(**dict(row)) if row else None

    def unblock_day(self, block_id: int) -> None:
        self._execute("UPDATE blocked_days SET active = 0 WHERE id = ?", (block_id,))

    def list_blocked_days(self, active_only: bool = False) -> list[BlockedDay]:
        sql = "SELECT * FROM blocked_days"
        params: tuple[Any, ...] = ()
        if active_only:
            sql += " WHERE active = 1"
        sql += " ORDER BY active DESC, scope ASC, block_date ASC, start_time ASC, end_time ASC, id DESC"
        rows = self._fetchall(sql, params)
        return [BlockedDay(**dict(row)) for row in rows]

    def slot_is_taken(self, booking_date: str, booking_time: str) -> bool:
        row = self._fetchone(
            """
            SELECT 1 FROM bookings
            WHERE booking_date = ? AND booking_time = ? AND status = 'confirmed'
            """,
            (booking_date, booking_time),
        )
        return row is not None

    def mark_reminder_sent(self, booking_id: int, minutes_before: int) -> bool:
        try:
            self._execute(
                """
                INSERT INTO reminder_log (booking_id, minutes_before, sent_at)
                VALUES (?, ?, ?)
                """,
                (booking_id, minutes_before, self.now_iso()),
            )
            return True
        except sqlite3.IntegrityError:
            return False

    def reminder_was_sent(self, booking_id: int, minutes_before: int) -> bool:
        row = self._fetchone(
            """
            SELECT 1 FROM reminder_log WHERE booking_id = ? AND minutes_before = ?
            """,
            (booking_id, minutes_before),
        )
        return row is not None

    def clear(self) -> None:
        with self.lock:
            self.conn.close()


def parse_time_hhmm(value: str) -> tuple[int, int]:
    hour, minute = value.split(":", 1)
    return int(hour), int(minute)


def build_available_slots(
    config: AppConfig,
    storage: Storage,
    booking_date: str,
) -> list[str]:
    target = datetime.strptime(booking_date, "%Y-%m-%d").date()
    block_weekends = config.business.block_weekends
    global_max_bookings = config.business.max_bookings_per_day

    if block_weekends and target.weekday() >= 5 and not storage.matching_special_days(booking_date):
        return []
    if storage.is_blocked(booking_date):
        return []

    from datetime import time
    from zoneinfo import ZoneInfo

    tz = ZoneInfo(config.business.timezone)
    date_obj = datetime.strptime(booking_date, "%Y-%m-%d").date()
    today = datetime.now(tz).date()
    if date_obj < today:
        return []

    interval = timedelta(minutes=config.business.working_hours.interval_minutes)
    duration = timedelta(minutes=config.business.working_hours.appointment_duration_minutes)

    now = datetime.now(tz)
    max_bookings = storage.max_bookings_for_date(booking_date, global_max_bookings)
    if max_bookings > 0 and storage.count_bookings_on_date(booking_date) >= max_bookings:
        return []

    slots: list[str] = []
    allowed_windows = storage.allowed_windows_for_date(booking_date)
    windows = allowed_windows or [(config.business.working_hours.start, config.business.working_hours.end)]

    for start_time, end_time in windows:
        window_start_value = start_time or config.business.working_hours.start
        window_end_value = end_time or config.business.working_hours.end
        window_start_hour, window_start_minute = parse_time_hhmm(window_start_value)
        window_end_hour, window_end_minute = parse_time_hhmm(window_end_value)
        window_start = datetime.combine(date_obj, time(window_start_hour, window_start_minute), tzinfo=tz)
        window_end = datetime.combine(date_obj, time(window_end_hour, window_end_minute), tzinfo=tz)

        current = window_start
        while current + duration <= window_end:
            if current.date() == today and current <= now:
                current += interval
                continue
            slot = current.strftime("%H:%M")
            if not storage.slot_is_taken(booking_date, slot):
                slots.append(slot)
            current += interval

    slots = sorted(set(slots))
    return slots
