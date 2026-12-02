# SQLite Analytics REST API & Web Dashboard (Python)

Лёгкий zero-dependency REST API + встроенный веб-дашборд на **Python 3 + SQLite** для учёта заказов, аналитики выручки по каналам и KPI в реальном времени.

## Возможности
- **REST API:** `GET /api/orders`, `POST /api/orders`, `GET /api/metrics` (SQL-агрегации `SUM`, `COUNT`, `AVG`, разбивка по каналам продаж и статусам).
- **Встроенный веб-дашборд (`/`):** визуализация KPI, таблица последних заказов и форма добавления сделки без перезагрузки страницы.
- **Чистый код:** 0 сторонних библиотек, полная изоляция БД и интеграционные тесты (`unittest`).

## Быстрый запуск
```bash
python api_server.py
# Открыть в браузере: http://127.0.0.1:8091
```

## Тесты
```bash
python -m unittest test_api.py -v
```

---
Разработано в **[LabDev](https://labdev-work.github.io/)** · Связь: [@labdev_work](https://t.me/labdev_work)
