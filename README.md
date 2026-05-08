# Telegram bot for manicure bookings

This project contains:

- Telegram bot for client booking
- Date and time slot selection
- Contact details collection during booking
- Reminder system with configurable offsets
- Web admin panel for managing bookings
- Special day rules for full-day closures and custom time windows
- Canceling bookings with a reason and rescheduling them

## Quick start

1. Copy `config.example.yaml` to `config.yaml`.
2. Fill in the bot token and admin credentials.
3. Run:

```bash
python3 app.py
```

Or use the helper scripts:

```bash
./start.sh
./start_site.sh
```

The app starts:

- the Telegram long-polling worker
- the reminder worker
- the web admin server

## Admin panel

Open the configured web address from `config.yaml`, for example:

```text
http://127.0.0.1:8080
```

## What the client sees

- `Записаться`
- month calendar
- free time slots
- fields for name and phone
- confirmation screen

## Notes

- By default the project uses SQLite.
- If reminders are disabled in config, the scheduler stays idle.
- Use `admin_chat_id` if you want the bot to notify an admin account after each booking.
- Special days are managed from the web admin panel.
