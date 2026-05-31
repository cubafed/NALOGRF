# Контекст проекта для Cursor

## Что за проект

**NALOGRF** — веб-сервис (SaaS) для расчёта НДФЛ по операциям с криптовалютой.
Резидент РФ вгружает историю сделок с бирж → получает налоговую базу, сумму
налога, PDF-отчёт и XML-декларацию 3-НДФЛ для ФНС.

Репозиторий: `github.com/cubafed/NALOGRF`, ветка разработки: `claude/amazing-ritchie-ri2Go`.

---

## Что уже сделано (Фаза 0 + начало Фазы 1)

### Структура

```
packages/tax_core/   ← чистое ядро расчёта (без веба, без FastAPI)
  money.py           ← Decimal-арифметика, запрет float, round_tax/round_rub
  models/
    transaction.py   ← NormalizedTx, TxType (StrEnum), ACQUISITION/DISPOSAL типы
    lot.py           ← Lot (изменяемый), ConsumedLot, DisposalResult
    result.py        ← YearResult (итог по году)
  engine/
    fifo.py          ← FifoLedger — FIFO-учёт лотов с трассировкой списаний
    calculator.py    ← calculate_year() — главная функция расчёта
  rates/
    cbr.py           ← RateProvider (Protocol) + StaticRateProvider (заглушка)
  rules/
    base.py          ← TaxRules (Protocol) + get_rules(year) — реестр правил
    y2024.py         ← правила 2024: 13% до 5 млн ₽, 15% сверх
    y2025.py         ← правила 2025: 13% до 2.4 млн ₽, 15% сверх
tests/
  test_money.py      ← тесты Decimal-арифметики
  test_fifo.py       ← golden-тесты FIFO (4 сценария)
  test_calculator.py ← сквозные тесты расчёта (6 сценариев)
docs/ROADMAP.md      ← полный план реализации
```

### Технические решения

- **Decimal везде**: `float` в денежной логике запрещён, кидает `TypeError`
- **precision = 50**: в `getcontext().prec` для промежуточных вычислений
- **round_tax**: округление до полного рубля по НК (50 коп → вверх)
- **FIFO с трассировкой**: `ConsumedLot` фиксирует какой лот и сколько списано
- **Правила по годам**: `get_rules(2025)` → объект с методом `compute_tax(base, used_threshold)`
- **Тесты**: 14 golden-тестов, все зелёные (pytest + ruff clean)

---

## Ключевые типы (кратко)

```python
# Операция после нормализации
NormalizedTx(ts, type: TxType, asset: str, amount: Decimal,
             rub_value: Decimal, fee_rub: Decimal)

# Типы операций
TxType: BUY | SELL | TRADE | TRANSFER | MINING | STAKING | AIRDROP | P2P | ...

# TRANSFER между своими кошельками — НЕ доход, calculator.py его игнорирует
# MINING/STAKING/AIRDROP — приобретение (пополняют лоты)
# SELL/P2P — выбытие (списывают лоты по FIFO)

# Главная функция
result: YearResult = calculate_year(
    year=2025,
    txs=[...],                    # Iterable[NormalizedTx]
    used_threshold_rub=Decimal("0"),  # порог 13%, занятый зарплатой/прочим
    opening_ledger=None,          # лоты с прошлого года, если есть
)

# Результат
result.tax_base_rub    # налоговая база
result.tax_rub         # исчисленный налог
result.disposals       # tuple[DisposalResult] — каждое выбытие с трассировкой
result.remaining_lots  # непроданные остатки
result.warnings        # предупреждения (нехватка лотов и т.п.)
```

---

## Что делать дальше (приоритеты)

### Следующий шаг — Фаза 1: боевые курсы ЦБ и нормализатор

**1. Боевой провайдер курсов ЦБ РФ** (`packages/tax_core/rates/cbr.py`):
- Загружать daily XML с `https://www.cbr.ru/scripts/XML_daily.asp?date_req=DD/MM/YYYY`
- Кэшировать в dict/файл по дате — курс фиксируется навсегда
- Поднимать `LookupError` если курса нет (выходные/праздники → берём предыдущий)
- Добавить `rate_source` = `"CBR"` в каждую операцию для аудита

**2. Нормализатор** (`packages/tax_core/normalizer.py`):
- Принимает `RawTransaction` (сырая запись из CSV/API) → возвращает `NormalizedTx`
- Оценивает каждую "ногу" в рублях:
  - `RUB` → как есть
  - `USD/EUR` → курс ЦБ на дату
  - `USDT/USDC` (стейблы) → котировка к USD × курс ЦБ
  - `BTC/ETH/...` → рыночная котировка в ₽ (CoinGecko или Binance klines)
- `TRADE` (крипта↔крипта) → разбивает на пару `SELL` + `BUY`
- Дедупликация по `external_id`

**3. CSV-парсеры** (`packages/tax_core/importers/`):
- `binance.py` — парсинг экспорта Binance (Transaction History CSV)
- `bybit.py` — парсинг экспорта Bybit
- `okx.py` — парсинг экспорта OKX
- `generic.py` — универсальный маппер колонок для прочих бирж

### После этого — Фаза 2: веб (FastAPI + React)

FastAPI-слой поверх `tax_core` (без изменений в ядре):
- `POST /projects` — создать проект (год, резидентство)
- `POST /projects/{id}/imports` — загрузить CSV
- `GET  /projects/{id}/transactions` — предпросмотр нормализованных операций
- `POST /projects/{id}/calculate` — запустить расчёт
- `GET  /projects/{id}/result` — YearResult + трассировка
- `GET  /projects/{id}/report.pdf` — PDF-отчёт
- `GET  /projects/{id}/declaration.xml` — XML 3-НДФЛ

---

## Важные налоговые детали (не ошибись!)

- Крипта = **имущество** (ФЗ 418-ФЗ от 29.11.2024)
- Ставки для крипты в 2025: **13% до 2.4 млн ₽**, **15% сверх** (НЕ прогрессия до 22%)
- Доход с иностранных бирж → **Приложение 2** декларации (не Приложение 1)
- **TRANSFER между своими кошельками** — не доход, не трогать лоты
- Убыток → налог = 0 (перенос убытков на след. год спорен, по умолчанию НЕ делаем)
- Всегда фиксировать **источник курса** для аудита (поле `rate_source`)
- Метод FIFO **не закреплён** в НК для крипты — делаем настраиваемым

---

## Как запустить

```bash
# Установить зависимости
python3 -m pip install pytest ruff

# Тесты
python3 -m pytest          # 14 passed

# Линтер
ruff check .               # All checks passed
```

---

## Стек (финальный план)

| Слой | Технология |
|---|---|
| Ядро расчёта | Python 3.12, Decimal, dataclasses |
| API | FastAPI + Pydantic |
| Фронтенд | React + TypeScript (Vite), TanStack Query, Zod |
| БД | PostgreSQL + Redis |
| Отчёты | WeasyPrint (PDF), lxml + xmlschema (XML ФНС) |
| Курсы | ЦБ РФ XML API, CoinGecko / Binance klines |
