# NALOGRF

Калькулятор **2/3-НДФЛ** по операциям с криптовалютой (РФ): из истории сделок
считает налоговую базу и НДФЛ, формирует отчёт, данные для 3-НДФЛ и XML для ФНС.

> ⚠️ **Не является налоговой консультацией.** Сверяйте расчёт с актуальной
> редакцией НК РФ и разъяснениями ФНС/Минфина. Подробности и план — в
> [docs/ROADMAP.md](docs/ROADMAP.md).

## Статус

**Фаза 0–1 (ядро):** `tax_core` — Decimal, FIFO, правила 2024/2025, нормализатор, импортеры CSV.

**Фаза 2 (веб MVP):** FastAPI + React — загрузка CSV → предпросмотр → расчёт → результат.

## Как запустить

### Требования

- Python 3.12+ ([uv](https://docs.astral.sh/uv/) рекомендуется)
- Node.js 20+ (для фронтенда)

### 1. API (бэкенд)

```bash
cd /Users/daviddaler/Documents/hrq
source $HOME/.local/bin/env   # если используете uv
uv sync
uv run uvicorn apps.api.main:app --reload --port 8000
```

> Запускайте uvicorn **из корня репозитория** (`hrq/`), не из `apps/api/`.

API: http://localhost:8000  
Документация: http://localhost:8000/docs

### 2. Web (фронтенд)

```bash
cd apps/web
npm install
npm run dev
```

Приложение: http://localhost:5173

### Docker (опционально)

```bash
docker compose -f infra/docker-compose.yml up --build
```

## Тесты

```bash
uv run pytest tests/ -v
uv run ruff check .
```

## Структура

```
apps/
  api/          FastAPI REST
  web/          React + Vite
packages/
  tax_core/     ядро расчёта (без веб-зависимостей)
tests/          unit + API тесты
infra/          docker-compose
docs/ROADMAP.md план реализации
```

## API (MVP)

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/projects` | создать проект |
| POST | `/projects/{id}/imports` | загрузить CSV (binance/bybit/okx) |
| GET | `/projects/{id}/transactions` | список операций |
| POST | `/projects/{id}/calculate` | расчёт НДФЛ |
| GET | `/projects/{id}/result` | последний результат |

## Стек

Python 3.12, FastAPI, SQLAlchemy, SQLite · React, TypeScript, Vite, TanStack Query
