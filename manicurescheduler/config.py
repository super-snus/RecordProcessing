from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


def strip_json_comments(text: str) -> str:
    result: list[str] = []
    in_string = False
    escape = False
    i = 0
    length = len(text)

    while i < length:
        char = text[i]
        nxt = text[i + 1] if i + 1 < length else ""

        if in_string:
            result.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            i += 1
            continue

        if char == '"':
            in_string = True
            result.append(char)
            i += 1
            continue

        if char == "/" and nxt == "/":
            i += 2
            while i < length and text[i] not in "\r\n":
                i += 1
            continue

        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < length and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue

        result.append(char)
        i += 1

    return "".join(result)


class TelegramConfig(BaseModel):
    token: str
    admin_chat_id: int = 0
    bot_name: str = "Маникюр записи"


class WorkingHoursConfig(BaseModel):
    start: str = "09:00"
    end: str = "18:00"
    interval_minutes: int = 60
    appointment_duration_minutes: int = 60


class BusinessConfig(BaseModel):
    salon_name: str = "Studio Nails"
    service_name: str = "Маникюр"
    timezone: str = "Asia/Krasnoyarsk"
    address: str = ""
    phone: str = ""
    block_weekends: bool = True
    max_bookings_per_day: int = 0
    working_hours: WorkingHoursConfig = Field(default_factory=WorkingHoursConfig)


class ReminderConfig(BaseModel):
    enabled: bool = True
    before_minutes: list[int] = Field(default_factory=lambda: [1440, 120])
    text: str = "Напоминаем о записи."

    @field_validator("before_minutes", mode="before")
    @classmethod
    def normalize_before_minutes(cls, value: Any) -> list[int]:
        if value is None:
            return []
        if isinstance(value, int):
            return [value]
        if isinstance(value, list):
            return [int(item) for item in value]
        raise TypeError("before_minutes must be int, list[int], or null")


class AdminConfig(BaseModel):
    username: str = "admin"
    password: str = "change-me-now"
    secret_key: str = "change-this-secret"


class WebConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8080


class DatabaseConfig(BaseModel):
    path: str = "data/bookings.sqlite3"


class AppConfig(BaseModel):
    telegram: TelegramConfig
    business: BusinessConfig = Field(default_factory=BusinessConfig)
    reminders: ReminderConfig = Field(default_factory=ReminderConfig)
    admin: AdminConfig = Field(default_factory=AdminConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)

    @property
    def timezone(self):
        from zoneinfo import ZoneInfo

        return ZoneInfo(self.business.timezone)


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    config_path = Path(path)
    if not config_path.exists():
        candidates = [Path("config.yaml"), Path("config.yml"), Path("config.json")]
        for candidate in candidates:
            if candidate.exists():
                config_path = candidate
                break
        else:
            raise FileNotFoundError(
                "Config file not found. Copy config.example.yaml to config.yaml first."
            )

    raw_text = config_path.read_text(encoding="utf-8")
    if config_path.suffix.lower() == ".json":
        raw = json.loads(strip_json_comments(raw_text))
    else:
        raw = yaml.safe_load(raw_text)
    return AppConfig.model_validate(raw)
