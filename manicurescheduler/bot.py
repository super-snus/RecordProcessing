from __future__ import annotations

import calendar
import json
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from html import escape
from typing import Any

from .config import AppConfig
from .storage import Storage, build_available_slots
from .telegram_api import TelegramAPI


def month_bounds(year: int, month: int) -> tuple[int, int]:
    last_day = calendar.monthrange(year, month)[1]
    return 1, last_day


def calendar_keyboard(year: int, month: int) -> dict[str, Any]:
    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    rows = [
        [
            {"text": "⟵", "callback_data": f"cal:{prev_year}:{prev_month}"},
            {"text": f"{calendar.month_name[month]} {year}", "callback_data": "noop"},
            {"text": "⟶", "callback_data": f"cal:{next_year}:{next_month}"},
        ]
    ]
    days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    rows.append([{"text": item, "callback_data": "noop"} for item in days])
    grid = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
    for week in grid:
        row = []
        for day in week:
            if day == 0:
                row.append({"text": " ", "callback_data": "noop"})
            else:
                iso = f"{year:04d}-{month:02d}-{day:02d}"
                row.append({"text": str(day), "callback_data": f"date:{iso}"})
        rows.append(row)
    return {"inline_keyboard": rows}


def times_keyboard(date_str: str, slots: list[str]) -> dict[str, Any]:
    rows = []
    row: list[dict[str, str]] = []
    for slot in slots:
        row.append({"text": slot, "callback_data": f"time:{date_str}:{slot}"})
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([{ "text": "Выбрать другую дату", "callback_data": "back:calendar" }])
    return {"inline_keyboard": rows}


def confirm_keyboard() -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "Подтвердить", "callback_data": "confirm:yes"},
                {"text": "Отмена", "callback_data": "confirm:no"},
            ]
        ]
    }


@dataclass(slots=True)
class BotRunner:
    config: AppConfig
    storage: Storage
    api: TelegramAPI

    def run(self) -> None:
        offset = None
        print("[bot] long polling started")
        while True:
            try:
                updates = self.api.get_updates(offset=offset, timeout=30)
                for update in updates:
                    offset = update["update_id"] + 1
                    if "message" in update:
                        self.handle_message(update["message"])
                    elif "callback_query" in update:
                        self.handle_callback(update["callback_query"])
            except Exception as exc:
                print(f"[bot] polling error: {exc}")
                time.sleep(3)

    def handle_message(self, message: dict[str, Any]) -> None:
        chat_id = message["chat"]["id"]
        tg_user = message.get("from", {})
        text = message.get("text", "")
        if text in {"/start", "/help"}:
            self.storage.clear_user_state(chat_id)
            self.api.send_message(
                chat_id,
                self.welcome_text(),
                reply_markup={
                    "keyboard": [
                        [{"text": "Записаться"}],
                        [{"text": "Мои записи"}],
                    ],
                    "resize_keyboard": True,
                    "one_time_keyboard": False,
                },
            )
            return
        if text == "Записаться":
            now = datetime.now(self.config.timezone)
            self.storage.set_user_state(chat_id, "choose_date", {})
            self.api.send_message(
                chat_id,
                "Выберите удобную дату записи:",
                reply_markup=calendar_keyboard(now.year, now.month),
            )
            return
        if text == "Мои записи":
            self.send_my_bookings(chat_id)
            return

        state = self.storage.get_user_state(chat_id)
        if not state:
            self.api.send_message(chat_id, "Нажмите «Записаться», чтобы выбрать дату и время.")
            return

        step = state["state"]
        payload = state["payload"]
        if step == "enter_name":
            payload["client_name"] = text.strip()
            self.storage.set_user_state(chat_id, "enter_phone", payload)
            self.api.send_message(chat_id, "Теперь отправьте номер телефона для связи.")
            return
        if step == "enter_phone":
            payload["client_phone"] = text.strip()
            self.storage.set_user_state(chat_id, "enter_note", payload)
            self.api.send_message(chat_id, "Если хотите, добавьте комментарий к записи. Или напишите `-`.")
            return
        if step == "enter_note":
            payload["note"] = "" if text.strip() == "-" else text.strip()
            self.storage.set_user_state(chat_id, "confirm", payload)
            self.api.send_message(
                chat_id,
                self.summary_text(payload),
                reply_markup=confirm_keyboard(),
            )
            return
        self.api.send_message(chat_id, "Используйте кнопки ниже или начните запись заново.")

    def handle_callback(self, query: dict[str, Any]) -> None:
        callback_id = query["id"]
        data = query.get("data", "")
        message = query["message"]
        chat_id = message["chat"]["id"]
        message_id = message["message_id"]
        self.api.answer_callback_query(callback_id)

        if data == "noop":
            return
        if data.startswith("cal:"):
            _, year, month = data.split(":")
            self.api.edit_message_text(
                chat_id,
                message_id,
                "Выберите удобную дату записи:",
                reply_markup=calendar_keyboard(int(year), int(month)),
            )
            return
        if data.startswith("date:"):
            _, booking_date = data.split(":", 1)
            slots = build_available_slots(self.config, self.storage, booking_date)
            if not slots:
                self.api.edit_message_text(
                    chat_id,
                    message_id,
                    f"На {booking_date} нет свободных слотов. Выберите другую дату.",
                    reply_markup=calendar_keyboard(*map(int, booking_date.split("-")[:2])),
                )
                return
            payload = {"booking_date": booking_date}
            self.storage.set_user_state(chat_id, "choose_time", payload)
            self.api.edit_message_text(
                chat_id,
                message_id,
                f"Свободные слоты на {booking_date}:",
                reply_markup=times_keyboard(booking_date, slots),
            )
            return
        if data.startswith("time:"):
            _, booking_date, booking_time = data.split(":", 2)
            payload = {"booking_date": booking_date, "booking_time": booking_time}
            self.storage.set_user_state(chat_id, "enter_name", payload)
            self.api.send_message(chat_id, f"Вы выбрали {booking_date} в {booking_time}. Теперь введите имя клиента.")
            return
        if data == "back:calendar":
            now = datetime.now(self.config.timezone)
            self.storage.set_user_state(chat_id, "choose_date", {})
            self.api.edit_message_text(
                chat_id,
                message_id,
                "Выберите удобную дату записи:",
                reply_markup=calendar_keyboard(now.year, now.month),
            )
            return
        if data.startswith("confirm:"):
            answer = data.split(":", 1)[1]
            state = self.storage.get_user_state(chat_id)
            if not state:
                self.api.send_message(chat_id, "Сессия записи уже неактивна. Начните заново.")
                return
            if answer == "no":
                self.storage.clear_user_state(chat_id)
                self.api.send_message(chat_id, "Запись отменена. Если хотите, начните заново.")
                return
            payload = state["payload"]
            booking_id = self.storage.add_booking(
                tg_id=chat_id,
                client_name=payload.get("client_name", ""),
                client_phone=payload.get("client_phone", ""),
                booking_date=payload.get("booking_date", ""),
                booking_time=payload.get("booking_time", ""),
                client_username=message.get("from", {}).get("username", ""),
                note=payload.get("note") or None,
            )
            self.storage.clear_user_state(chat_id)
            self.api.edit_message_text(
                chat_id,
                message_id,
                f"Запись подтверждена. Номер заявки: #{booking_id}",
            )
            self.notify_admin(booking_id)
            return
        if data == "my_bookings":
            self.send_my_bookings(chat_id)

    def notify_admin(self, booking_id: int) -> None:
        admin_chat_id = self.config.telegram.admin_chat_id
        if not admin_chat_id:
            return
        booking = self.storage.get_booking(booking_id)
        if not booking:
            return
        text = (
            f"Новая запись #{booking.id}\n"
            f"{escape(booking.booking_date)} {escape(booking.booking_time)}\n"
            f"{escape(booking.client_name)} | {escape(booking.client_phone)}\n"
            f"@{escape(booking.client_username or '-')}"
        )
        try:
            self.api.send_message(admin_chat_id, text)
        except Exception as exc:
            print(f"[bot] admin notify failed: {exc}")

    def send_my_bookings(self, chat_id: int) -> None:
        bookings = [b for b in self.storage.list_bookings() if b.tg_id == chat_id]
        if not bookings:
            self.api.send_message(chat_id, "У вас пока нет записей.")
            return
        lines = ["Ваши записи:"]
        for booking in bookings[:10]:
            status = "отменена" if booking.status == "canceled" else "активна"
            lines.append(
                f"#{booking.id}: {escape(booking.booking_date)} {escape(booking.booking_time)} - {status}"
            )
        self.api.send_message(chat_id, "\n".join(lines))

    def welcome_text(self) -> str:
        return (
            f"Добро пожаловать в {self.config.business.salon_name}.\n\n"
            "Здесь можно записаться на маникюр, выбрать дату и время, "
            "а также оставить контактные данные для связи."
        )

    def summary_text(self, payload: dict[str, Any]) -> str:
        note = payload.get("note") or "-"
        return (
            "<b>Проверьте запись</b>\n"
            f"Дата: {escape(str(payload.get('booking_date', '')))}\n"
            f"Время: {escape(str(payload.get('booking_time', '')))}\n"
            f"Имя: {escape(str(payload.get('client_name', '')))}\n"
            f"Телефон: {escape(str(payload.get('client_phone', '')))}\n"
            f"Комментарий: {escape(str(note))}\n\n"
            "Подтвердить запись?"
        )


class ReminderWorker:
    def __init__(self, config: AppConfig, storage: Storage, api: TelegramAPI):
        self.config = config
        self.storage = storage
        self.api = api

    def run(self) -> None:
        if not self.config.reminders.enabled or not self.config.reminders.before_minutes:
            print("[reminder] disabled")
            return
        print("[reminder] worker started")
        while True:
            try:
                self.tick()
            except Exception as exc:
                print(f"[reminder] error: {exc}")
            time.sleep(60)

    def tick(self) -> None:
        tz = self.config.timezone
        now = datetime.now(tz)
        bookings = self.storage.list_upcoming_bookings()
        offsets = self.config.reminders.before_minutes
        for booking in bookings:
            booking_dt = datetime.strptime(
                f"{booking.booking_date} {booking.booking_time}",
                "%Y-%m-%d %H:%M",
            ).replace(tzinfo=tz)
            delta_minutes = int((booking_dt - now).total_seconds() // 60)
            if delta_minutes < 0:
                continue
            for offset in offsets:
                if abs(delta_minutes - offset) <= 1 and self.storage.mark_reminder_sent(booking.id, offset):
                    text = (
                        f"{self.config.reminders.text}\n\n"
                        f"Запись #{booking.id}\n"
                        f"{booking.booking_date} {booking.booking_time}\n"
                        f"{booking.client_name}"
                    )
                    try:
                        self.api.send_message(booking.tg_id, text)
                    except Exception as exc:
                        print(f"[reminder] send failed: {exc}")
