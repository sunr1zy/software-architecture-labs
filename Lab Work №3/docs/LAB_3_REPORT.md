# Лабораторная работа №3. Принципы проектирования на уровне методов и классов

## Титульный блок

| Поле | Значение |
|---|---|
| **Учащийся** | Мильто Семён Евгеньевич |
| **Группа** | РИС-23-1 |
| **Вариант** | Тема ВКР — «Разработка сервиса для управления взаимодействием арендодателя и арендаторов» (Telegram-бот «АрендаБот») |
| **Ссылка на работу №1** | [LAB_1_REPORT.md](https://github.com/sunr1zy/software-architecture-labs/blob/lab-1/Lab%20Work%20%E2%84%961/docs/LAB_1_REPORT.md) |
| **Ссылка на работу №2** | [LAB_2_REPORT.md](https://github.com/sunr1zy/software-architecture-labs/blob/lab-2/Lab%20Work%20%E2%84%962/docs/LAB_2_REPORT.md) |
| **Хранилище** | <https://github.com/sunr1zy/software-architecture-labs> |
| **Выбранный вариант использования** | UC-08 [FR-08] Передать показания счётчиков (с расширением UC-10 [FR-10] и включением UC-09 [FR-09]) |

**Тема:** Использование принципов проектирования на уровне методов и классов.

**Цель:** Получить опыт проектирования и реализации модулей с использованием принципов KISS, YAGNI, DRY, SOLID и других.

---

## Краткое описание выбранного варианта использования

Арендатор присылает боту фото счётчика. Система сохраняет фото, распознаёт показание и предлагает его подтвердить; при низкой уверенности распознавания просит ввести число вручную. Подтверждённое показание проверяется на правдоподобие (не меньше предыдущего, нет резкого скачка расхода), по нему считаются расход и сумма по тарифу. Затем показание сохраняется, и если переданы все счётчики объекта, закрывается обязательство «передача показаний», а арендодатель получает уведомление.

Сценарий выбран потому, что в нём больше всего деловой логики (сразу три требования: FR-08, FR-09, FR-10) и он задействует все слои и все типы внешних зависимостей. Это база данных, файловое хранилище, внешний сервис распознавания и очередь сообщений. В срезе участвуют 7 из 12 компонентов контейнера Bot Backend: Telegram Handlers, MeterReadingService, BillingCalculator, OcrClient, FileStorageAdapter, Repositories и EventPublisher.

Код написан на Python, как и выбрано в ЛР-2 (Python, aiogram 3, SQLAlchemy 2), поэтому фрагменты ниже — на Python, а не на TypeScript из шаблона.

---

## Оглавление

1. [Диаграмма контейнеров](#1-диаграмма-контейнеров)
2. [Диаграмма компонентов](#2-диаграмма-компонентов)
3. [Диаграмма последовательности](#3-диаграмма-последовательности)
4. [Модель базы данных](#4-модель-базы-данных)
5. [Применение основных принципов разработки](#5-применение-основных-принципов-разработки)
6. [Дополнительные принципы разработки](#6-дополнительные-принципы-разработки)

---

## 1. Диаграмма контейнеров

Это диаграмма контейнеров из работы №2 без изменений. Красной рамкой выделен контейнер, который детализируется в этой работе.

![Диаграмма контейнеров](./c4/02-containers.png)

Детализируемый контейнер — **Bot Backend** (Python 3.12, aiogram 3, aiohttp). В нём сосредоточена вся бизнес-логика сценария UC-08. Остальные контейнеры участвуют в сценарии как получатели запросов: Main DB (PostgreSQL), File Storage (S3) и Message Broker (RabbitMQ). Исходный текст диаграммы — [`c4/02-containers.puml`](./c4/02-containers.puml); в нём выделение задано тегом `focus`.

---

## 2. Диаграмма компонентов

Это диаграмма компонентов Bot Backend из работы №2. Компоненты, через которые проходит срез UC-08, выделены и пронумерованы так же, как в таблице ниже. Исходный текст — [`c4/03-components.puml`](./c4/03-components.puml).

![Диаграмма компонентов](./c4/03-components.png)

| № | Компонент | Роль | Функциональное требование | Файл с кодом |
|---|---|---|---|---|
| [1] | `Telegram Handlers` | Контроллер (единственный слой, знающий о Telegram) | FR-08, FR-10 (диалог) | [`bot/meter_handlers.py`](../src/arendabot/bot/meter_handlers.py), [`bot/texts.py`](../src/arendabot/bot/texts.py) |
| [2] | `MeterReadingService` | Прикладная служба | FR-08, FR-10 | [`application/meter_reading_service.py`](../src/arendabot/application/meter_reading_service.py), [`application/ports.py`](../src/arendabot/application/ports.py), [`application/dto.py`](../src/arendabot/application/dto.py) |
| [3] | `BillingCalculator` | Предметная область (доменная служба и модель) | FR-08 (проверки), FR-09 (расчёт) | [`domain/readings.py`](../src/arendabot/domain/readings.py), [`domain/billing.py`](../src/arendabot/domain/billing.py) |
| [4] | `OcrClient` | Интеграция с сервисом распознавания | FR-10, NFR-04 | [`infrastructure/ocr_client.py`](../src/arendabot/infrastructure/ocr_client.py) |
| [5] | `FileStorageAdapter` | Интеграция с S3 | FR-08 (фото), NFR-03 | [`infrastructure/file_storage.py`](../src/arendabot/infrastructure/file_storage.py) |
| [6] | `Repositories` | Хранилище | — (NFR-03: доступ только к своим данным) | [`infrastructure/db/repositories.py`](../src/arendabot/infrastructure/db/repositories.py), [`infrastructure/db/tables.py`](../src/arendabot/infrastructure/db/tables.py) |
| [7] | `EventPublisher` | Публикация событий в очередь | FR-08 (уведомить арендодателя) | [`infrastructure/event_publisher.py`](../src/arendabot/infrastructure/event_publisher.py) |
| — | Корень композиции | Сборка зависимостей | — | [`bootstrap.py`](../src/arendabot/bootstrap.py) |

---

## 3. Диаграмма последовательности

Сценарий UC-08 для одного счётчика. Он состоит из двух запросов к боту: «прислал фото» и «подтвердил значение». Все участники — настоящие элементы моделей C4 из пунктов 1–2, а номера в квадратных скобках совпадают с номерами компонентов. Исходный текст на Mermaid — [`sequence.mmd`](./sequence.mmd).

![Диаграмма последовательности](./sequence.png)

**Пояснения к сценарию:**

В первом запросе обработчик скачивает фото из Telegram и вызывает `recognize_photo`. Служба проверяет, что счётчик принадлежит договору этого арендатора, сохраняет фото в S3 и передаёт его в OcrClient. **Первая ветвь `alt`** срабатывает, если уверенность ниже 0,8: арендатору приходит просьба ввести число вручную (NFR-04). Иначе бот показывает распознанное значение с кнопками «Верно» и «Исправить».

Во втором запросе служба загружает историю показаний, и предметная область проверяет новое значение. **Вторая ветвь `alt`**: если показание меньше предыдущего, бросается `ReadingRejected`, ничего не сохраняется, и бот просит проверить число. Если проверка пройдена, считается расход и сумма, показание сохраняется. **Ветвь `opt`**: если это был последний непереданный счётчик объекта, закрывается обязательство за период. После `COMMIT` в RabbitMQ публикуется событие для арендодателя, и клиент получает итог: расход и сумму к оплате.

---

## 4. Модель базы данных

Модель Main DB (PostgreSQL 16) в нотации Crow's Foot. Исходный текст на Mermaid — [`erd.mmd`](./erd.mmd); та же схема в коде — [`tables.py`](../src/arendabot/infrastructure/db/tables.py).

![Базы данных](./db-classes.png)

```mermaid
erDiagram
    users ||--o{ properties : "сдаёт (landlord_id)"
    users ||--o{ contract_tenants : "снимает (tenant_id)"
    contracts ||--o{ contract_tenants : "арендаторы"
    properties ||--o{ contracts : "сдаётся по"
    contracts ||--o{ invitations : "приглашения"
    properties ||--|{ meters : "оборудован"
    meters ||--o{ meter_readings : "показания"
    contracts ||--o{ obligations : "обязательства"
    obligations |o--o{ meter_readings : "закрывается"
    obligations ||--o{ payment_receipts : "подтверждается"
    files |o--o| meter_readings : "фото (photo_file_id)"
    files ||--o| payment_receipts : "скан (file_id)"
    users ||--o{ files : "загрузил"
    users ||--o{ meter_readings : "передал"
    users ||--o{ payment_receipts : "прислал"

    users {
        bigint id PK "NOT NULL"
        bigint telegram_id UK "NOT NULL"
        varchar full_name "NOT NULL, 200"
        varchar phone "NULL, 20"
        timestamptz pd_consent_at "NULL"
        boolean is_blocked "NOT NULL, default false"
        timestamptz created_at "NOT NULL"
    }
    properties {
        bigint id PK "NOT NULL"
        bigint landlord_id FK "NOT NULL → users"
        varchar title "NOT NULL, 100"
        varchar address "NOT NULL, 300"
        enum kind "NOT NULL: apartment|room|house|commercial"
        varchar timezone "NOT NULL"
        timestamptz created_at "NOT NULL"
    }
    contracts {
        bigint id PK "NOT NULL"
        bigint property_id FK "NOT NULL → properties"
        date starts_on "NOT NULL"
        date ends_on "NULL"
        numeric rent_amount "NOT NULL, (12,2)"
        smallint pay_day "NOT NULL, 1..28"
        smallint readings_day "NOT NULL, 1..28"
        enum utilities_scheme "NOT NULL"
        enum status "NOT NULL: draft|awaiting_tenant|active|finished|terminated"
    }
    contract_tenants {
        bigint contract_id PK,FK "NOT NULL → contracts"
        bigint tenant_id PK,FK "NOT NULL → users"
        boolean is_responsible "NOT NULL"
    }
    invitations {
        bigint id PK "NOT NULL"
        bigint contract_id FK "NOT NULL → contracts"
        varchar code UK "NOT NULL, 32"
        timestamptz expires_at "NOT NULL (+72 ч)"
        timestamptz used_at "NULL"
    }
    meters {
        bigint id PK "NOT NULL"
        bigint property_id FK "NOT NULL → properties"
        enum kind "NOT NULL: cold_water|hot_water|electricity|gas|heat"
        varchar title "NOT NULL, 60"
        varchar serial_no UK "NULL, 40"
        numeric tariff_rub "NOT NULL, (10,4)"
        boolean is_active "NOT NULL"
    }
    obligations {
        bigint id PK "NOT NULL"
        bigint contract_id FK "NOT NULL, UK(contract_id, period, kind)"
        date period "NOT NULL"
        enum kind "NOT NULL: rent|utilities|meter_readings"
        numeric amount "NULL, (12,2)"
        date due_date "NOT NULL"
        enum status "NOT NULL: planned|pending|overdue|done|done_late|cancelled"
        timestamptz completed_at "NULL"
    }
    meter_readings {
        bigint id PK "NOT NULL"
        bigint meter_id FK "NOT NULL, UK(meter_id, period)"
        bigint obligation_id FK "NULL → obligations"
        date period "NOT NULL"
        numeric value "NOT NULL, (12,3)"
        numeric consumption "NOT NULL, (12,3)"
        numeric amount "NOT NULL, (12,2)"
        enum source "NOT NULL: photo|manual"
        real confidence "NULL"
        boolean is_anomaly "NOT NULL"
        bigint photo_file_id FK,UK "NULL → files"
        bigint submitted_by FK "NOT NULL → users"
        timestamptz created_at "NOT NULL"
    }
    files {
        bigint id PK "NOT NULL"
        varchar storage_key UK "NOT NULL, 300"
        enum kind "NOT NULL: meter_photo|receipt|utility_bill"
        bigint uploaded_by FK "NOT NULL → users"
        timestamptz uploaded_at "NOT NULL"
    }
    payment_receipts {
        bigint id PK "NOT NULL"
        bigint obligation_id FK "NOT NULL → obligations"
        bigint file_id FK,UK "NOT NULL → files"
        enum purpose "NOT NULL: rent|utilities"
        text comment "NULL"
        bigint submitted_by FK "NOT NULL → users"
        timestamptz created_at "NOT NULL"
    }
```

**Пояснения:**

В модели 10 сущностей. Ядро — цепочка «арендодатель → объект → договор → обязательства за период». Показания привязаны к счётчику объекта, а чеки — к обязательству. Отдельной сущности «роль» нет: по A-04 роль определяется связью — пользователь является арендодателем через `properties.landlord_id` и арендатором через `contract_tenants`.

**Кратности.** Связь договора с арендаторами — многие-ко-многим (\*..\*). По A-09 на объекте бывают соарендаторы, а один арендатор может снимать несколько объектов, поэтому связь разрешена таблицей `contract_tenants` с признаком ответственного. У объекта счётчиков 1..\*, потому что при добавлении объекта всегда задаются счётчики (FR-01). Фото у показания необязательно (0..1): при ручном вводе его нет. Чек всегда ровно один файл (1 — 0..1, `file_id UNIQUE`). Ограничение `UNIQUE(meter_id, period)` даёт одно показание на счётчик за месяц: повторная передача заменяет значение.

**Почему тариф хранится прямо в счётчике (`meters.tariff_rub`), а не в отдельной таблице.** По A-06 тарифы владелец вводит вручную. Многотарифные счётчики и история тарифов пока не нужны (см. YAGNI, п. 5.2). Сумма за период при этом уже сохранена в `meter_readings.amount`, так что смена тарифа не искажает прошлые расчёты. Журнал уведомлений принадлежит Notification Worker и в срез UC-08 не входит, поэтому на диаграмме не показан.

---

## 5. Применение основных принципов разработки

**Структура кода** ([`../src`](../src)) повторяет слои компонентной модели:

```text
src/
├── arendabot/
│   ├── domain/            [3] правила проверки и расчёт — чистый Python, без зависимостей
│   ├── application/       [2] служба UC-08, порты (протоколы), команды и результаты
│   ├── infrastructure/    [4] [5] [6] [7] адаптеры: SQLAlchemy, httpx, S3, RabbitMQ + реализации в памяти
│   ├── bot/               [1] обработчики aiogram и тексты бота
│   └── bootstrap.py       корень композиции: сборка зависимостей и запуск контейнера
├── tests/                 16 автотестов (unittest)
├── demo.py                демонстрация сквозного сценария без внешних сервисов
└── requirements.txt
```

**Запуск.** Доменный слой, служба, тесты и демонстрация работают на стандартной библиотеке Python 3.10+. Внешние зависимости из `requirements.txt` нужны только адаптерам и самому боту (`python -m arendabot.bootstrap`).

```text
cd "Lab Work №3/src"
python -m unittest discover -s tests -t .      → Ran 16 tests … OK   (полный вывод: docs/run-tests.txt)
python demo.py                                  → диалог ниже       (полный вывод: docs/run-demo.txt)
```

Вывод `demo.py`: сценарий проходит обе ветви `alt` диаграммы последовательности.

```text
=== Счётчик «Электричество»: фото нечёткое → ручной ввод ===
Арендатор: [фото счётчика]
Бот: Не получилось уверенно распознать фото. Введите показание числом или пришлите другое фото.
Арендатор: 1230
Бот: Показание не принято:
     • Показание 1230 меньше предыдущего (12300)
     Проверьте и введите число ещё раз.
Арендатор: 13300
Бот: ✅ «Электричество»: 13300 принято.
     Расход: 1000, к оплате: 6430.00 ₽.
     Расход заметно выше обычного — арендодатель получит уведомление.
     Все показания за месяц переданы. Спасибо!
```

### Сводная таблица

| Принцип | Где применён | Фрагмент / файл | Что даёт |
|---|---|---|---|
| **KISS** | Правило «расход сильно выше обычного» | `ConsumptionSpike` в [`domain/readings.py`](../src/arendabot/domain/readings.py) | Аномалия определяется простым средним и множителем: правило понятно арендодателю и проверяется одним тестом |
| **YAGNI** | Тариф и расчёт суммы | `Tariff` в [`domain/billing.py`](../src/arendabot/domain/billing.py), `meters.tariff_rub` | Нет многотарифных счётчиков, истории тарифов и асинхронной очереди распознавания: меньше кода и таблиц, пока это не требуется |
| **DRY** | Завершение диалога в боте | `_submit_and_reply` в [`bot/meter_handlers.py`](../src/arendabot/bot/meter_handlers.py) | Два пути («подтвердил распознанное» и «ввёл вручную») сохраняют показание и отвечают об ошибках одним кодом |
| **SRP** | Разделение сценария на классы | `MeterReadingService`, `ReadingValidator`, `BillingCalculator`, `SqlReadingStore`, обработчики | У каждого класса одна причина для изменения: правила, тарифы, SQL и тексты меняются независимо |
| **OCP** | Проверка правдоподобия | `ReadingRule` + `ReadingValidator` в [`domain/readings.py`](../src/arendabot/domain/readings.py) | Новое правило — новый класс; валидатор и служба не меняются (есть тест) |
| **LSP** | Распознаватель показаний | Протокол `MeterRecognizer` в [`ports.py`](../src/arendabot/application/ports.py), `HttpOcrClient`, `FakeRecognizer` | Любая реализация соблюдает контракт «не бросает исключений, confidence ∈ [0; 1]»; служба работает с любой без проверок типа |
| **ISP** | Порты хранения | `MeterQueries`, `ReadingStore`, `ObligationStore`, `Transaction` в [`ports.py`](../src/arendabot/application/ports.py) | Клиент зависит только от нужных методов; тестовые реализации — по 1–2 метода, а не «репозиторий на всё» |
| **DIP** | Служба и её зависимости | Конструктор `MeterReadingService`, [`bootstrap.py`](../src/arendabot/bootstrap.py) | Служба знает только абстракции; PostgreSQL, S3, OCR и RabbitMQ подставляются в одном месте, а в тестах — заменяются реализациями в памяти |

### 5.1 KISS — «делай проще»

**Где:** [`domain/readings.py`](../src/arendabot/domain/readings.py), класс `ConsumptionSpike`.

```python
class ConsumptionSpike(ReadingRule):
    """Расход сильно выше обычного: принять, но пометить и предупредить арендодателя.

    KISS: «обычный» расход — простое среднее за последние периоды, без статистических моделей.
    """

    def __init__(self, factor: Decimal = Decimal("3"), min_periods: int = 3):
        self.factor = factor
        self.min_periods = min_periods

    def check(self, value, history):
        if history.previous is None or len(history.recent_consumptions) < self.min_periods:
            return None  # мало истории — не с чем сравнивать
        usual = sum(history.recent_consumptions) / len(history.recent_consumptions)
        consumption = value - history.previous
        if usual > 0 and consumption > usual * self.factor:
            return Violation("consumption_spike", Severity.FLAG, ...)
        return None
```

**Что даёт:** «Аномалию» можно было искать сезонными моделями или машинным обучением, но для частного арендодателя достаточно правила «расход больше чем в 3 раза выше среднего за последние месяцы». Его легко объяснить в уведомлении и проверить тестом. Показание при этом не отклоняется, а только помечается, так что ложное срабатывание ничего не ломает.

### 5.2 YAGNI — «не понадобится — не делай»

**Где:** [`domain/billing.py`](../src/arendabot/domain/billing.py) (`Tariff`) и сознательно не реализованное.

```python
@dataclass(frozen=True)
class Tariff:
    """Одноставочный тариф: рублей за единицу (м³, кВт·ч).

    YAGNI: многотарифные счётчики (день/ночь) и история изменения тарифов
    не поддерживаются — у целевой аудитории (A-02, A-06) их почти нет.
    """

    price_per_unit: Decimal
```

Сознательно **не** сделано:
- многотарифные счётчики и отдельная таблица тарифов с периодами действия: тариф — одно поле `meters.tariff_rub`;
- асинхронная очередь распознавания: в ЛР-2 выбран синхронный вызов OCR с таймаутом 5 с, и пока он укладывается в NFR-04, очередь не нужна;
- абстракция «мессенджер вообще»: по A-12 работаем только с Telegram, поэтому обработчики пишутся напрямую на aiogram, без своего слоя над ним;
- FR-19 и FR-20 (онлайн-оплата и передача показаний в УК) — Won't из ЛР-1.

**Что даёт:** Расчёт — одна строка `consumption * tariff.price_per_unit`, а модель данных — на 2 таблицы меньше. Если многотарифные счётчики появятся, изменения затронут только `Tariff` и `BillingCalculator`: остальной код получает тариф как готовый объект.

### 5.3 DRY — «не повторяйся»

**Где:** [`bot/meter_handlers.py`](../src/arendabot/bot/meter_handlers.py), функция `_submit_and_reply`.

```python
@router.callback_query(ReadingFlow.confirming, Confirm.filter(F.ok))
async def on_confirm(callback, state, meter_service, tenant_id):
    data = await state.get_data()
    await callback.answer()
    await _submit_and_reply(callback.message, state, meter_service, SubmitReadingCommand(
        tenant_id=tenant_id, meter_id=data["meter_id"], value=Decimal(data["value"]),
        source=ReadingSource.PHOTO, photo_key=data["photo_key"], confidence=data["confidence"]))


@router.message(ReadingFlow.manual_input, F.text)
async def on_manual_value(message, state, meter_service, tenant_id):
    ...
    await _submit_and_reply(message, state, meter_service, SubmitReadingCommand(
        tenant_id=tenant_id, meter_id=data["meter_id"], value=value,
        source=ReadingSource.MANUAL, photo_key=data.get("photo_key")))


async def _submit_and_reply(message, state, service, cmd) -> None:
    """Общий конец обоих путей — «подтвердил распознанное» и «ввёл вручную» (DRY)."""
    try:
        result = await service.submit_reading(cmd)
    except ReadingRejected as err:
        await state.set_state(ReadingFlow.manual_input)
        await message.answer(texts.rejected(err.violations))
        return
    except MeterNotFound:
        await state.clear()
        await message.answer(texts.METER_NOT_FOUND)
        return
    await state.clear()
    await message.answer(texts.accepted(result))
```

**Что даёт:** Показание приходит двумя путями: нажатие «Верно» после фото и ручной ввод числа. Обработка ошибок, переходы состояния диалога и текст ответа для обоих путей записаны один раз. Если поменяется реакция на отклонённое показание, править придётся одно место, и пути не разойдутся.

### 5.4 SRP — принцип единственной ответственности

**Где:** [`application/meter_reading_service.py`](../src/arendabot/application/meter_reading_service.py), [`domain/readings.py`](../src/arendabot/domain/readings.py), [`domain/billing.py`](../src/arendabot/domain/billing.py), [`infrastructure/db/repositories.py`](../src/arendabot/infrastructure/db/repositories.py), [`bot/meter_handlers.py`](../src/arendabot/bot/meter_handlers.py).

```python
# Служба только задаёт порядок шагов сценария — сама ничего не проверяет, не считает и не пишет SQL
history = await self._readings.history(meter.meter_id, before=period, depth=HISTORY_DEPTH)  # хранение
check = self._validator.validate(cmd.value, history)                                         # правила
if check.rejected:
    raise ReadingRejected(check.violations)
charge = self._billing.charge(history.previous, cmd.value, meter.tariff)                     # расчёт
await self._readings.add(NewReading(...))
...
await self._tx.commit()
await self._events.publish(ReadingAcceptedEvent(...))                                        # уведомление
```

| Класс | Единственная причина для изменения |
|---|---|
| `Telegram Handlers` | Меняется диалог в Telegram (кнопки, состояния, тексты) |
| `MeterReadingService` | Меняется порядок шагов сценария UC-08 |
| `ReadingValidator` + правила | Меняются правила правдоподобия показаний |
| `BillingCalculator` | Меняется способ расчёта суммы |
| `SqlReadingStore` и др. | Меняется схема БД или запросы |

**Что даёт:** Изменения не расползаются по коду. Например, новые правила проверки от арендодателей затрагивают только `domain/readings.py`, а переход с PostgreSQL на другую СУБД — только `infrastructure/db`. Каждый класс тестируется отдельно: доменные тесты не трогают ни бота, ни базу.

### 5.5 OCP — принцип открытости/закрытости

**Где:** [`domain/readings.py`](../src/arendabot/domain/readings.py).

```python
class ReadingRule(ABC):
    """Одно правило проверки. Новое правило — новый подкласс, валидатор не меняется (OCP)."""

    @abstractmethod
    def check(self, value: Decimal, history: ReadingHistory) -> Optional[Violation]: ...


class ReadingValidator:
    def __init__(self, rules: Sequence[ReadingRule]):
        self._rules = tuple(rules)

    def validate(self, value: Decimal, history: ReadingHistory) -> ValidationResult:
        found = (rule.check(value, history) for rule in self._rules)
        return ValidationResult(tuple(v for v in found if v is not None))


def default_validator() -> ReadingValidator:
    return ReadingValidator([NotNegative(), NotLessThanPrevious(), ConsumptionSpike()])
```

**Что даёт:** `ReadingValidator` закрыт для изменений и открыт для расширения. Новое правило из описания предметной области (например, «слишком много цифр» или «показание не изменилось три месяца подряд») добавляется новым подклассом и одной строкой в `default_validator()`. Тест `test_new_rule_plugs_in_without_changing_validator` подключает правило, которого нет в коде системы, и проверяет, что оно работает без правок валидатора.

### 5.6 LSP — принцип подстановки Барбары Лисков

**Где:** [`application/ports.py`](../src/arendabot/application/ports.py) (контракт), [`infrastructure/ocr_client.py`](../src/arendabot/infrastructure/ocr_client.py) и [`infrastructure/memory.py`](../src/arendabot/infrastructure/memory.py) (реализации).

```python
class MeterRecognizer(Protocol):
    async def recognize(self, photo: bytes) -> RecognitionResult:
        """Контракт для всех реализаций (LSP): не бросает исключений ни при плохом
        фото, ни при недоступности сервиса — возвращает RecognitionResult.failed();
        confidence всегда в диапазоне [0; 1]."""


class HttpOcrClient:                                   # реальный сервис распознавания
    async def recognize(self, photo: bytes) -> RecognitionResult:
        try:
            response = await self._client.post(self._url, files=..., timeout=self._timeout)
            ...
            confidence = min(max(float(data.get("confidence", 0.0)), 0.0), 1.0)
            return RecognitionResult(value=value, confidence=confidence)
        except (httpx.HTTPError, ValueError, InvalidOperation) as err:
            log.warning("OCR failed: %s", err)
            return RecognitionResult.failed()          # не исключение, а «не распознано»


class FakeRecognizer:                                  # для тестов и демонстрации
    async def recognize(self, photo: bytes) -> RecognitionResult:
        return self._answers.get(photo, RecognitionResult.failed())
```

**Что даёт:** Служба вызывает `recognize()` без `try/except` и без проверок, какая реализация ей досталась. Таймаут внешнего сервиса, ответ с ошибкой и «ничего не умеющий» распознаватель ведут к одному поведению: арендатора просят ввести число вручную. Это видно в тесте `test_any_recognizer_with_same_contract_fits`. Если реализация начнёт бросать исключения или вернёт confidence = 1,5, она нарушит контракт и сломает ветвь `alt` диаграммы. Поэтому контракт записан явно в протоколе, а `HttpOcrClient` приводит confidence к диапазону [0; 1].

### 5.7 ISP — принцип разделения интерфейсов

**Где:** [`application/ports.py`](../src/arendabot/application/ports.py).

```python
class MeterQueries(Protocol):
    async def get_for_tenant(self, meter_id: int, tenant_id: int) -> Optional[MeterInfo]: ...
    async def count_without_reading(self, property_id: int, period: date) -> int: ...


class ReadingStore(Protocol):
    async def history(self, meter_id: int, before: date, depth: int) -> ReadingHistory: ...
    async def add(self, reading: NewReading) -> int: ...


class ObligationStore(Protocol):
    async def complete_meter_readings(self, contract_id: int, period: date) -> bool: ...


class Transaction(Protocol):
    async def commit(self) -> None: ...
```

**Что даёт:** В ЛР-2 «Repositories» — один компонент. Но если сделать его одним интерфейсом, `MeterReadingService` зависел бы от десятков методов про объекты, чеки, подписки и отчёты, которые ему не нужны. Вместо этого каждый порт описывает только то, что нужно сценарию, по 1–2 метода. Тестовые реализации получаются короткими, а изменения в чужих методах (например, в работе с чеками у `PaymentConfirmationService`) не задевают эту службу.

### 5.8 DIP — принцип инверсии зависимостей

**Где:** [`application/meter_reading_service.py`](../src/arendabot/application/meter_reading_service.py) (зависит от абстракций) и [`bootstrap.py`](../src/arendabot/bootstrap.py) (подставляет реализации).

```python
# application/meter_reading_service.py — модуль верхнего уровня импортирует только порты
class MeterReadingService:
    def __init__(self, *, meters: MeterQueries, readings: ReadingStore, obligations: ObligationStore,
                 files: FileStorage, recognizer: MeterRecognizer, validator: ReadingValidator,
                 billing: BillingCalculator, events: EventPublisher, tx: Transaction,
                 min_confidence: float = 0.8, today: Callable[[], date] = date.today): ...


# bootstrap.py — единственное место, где абстракции связываются с реализациями
data["meter_service"] = MeterReadingService(
    meters=SqlMeterQueries(session),
    readings=SqlReadingStore(session),
    obligations=SqlObligationStore(session),
    tx=SqlTransaction(session),
    files=self._shared.files,            # S3FileStorage
    recognizer=self._shared.recognizer,  # HttpOcrClient
    events=self._shared.events,          # AmqpEventPublisher
    validator=default_validator(),
    billing=BillingCalculator(),
    min_confidence=self._shared.min_confidence,
)
```

**Что даёт:** Направление зависимостей обратно потоку вызовов: служба вызывает базу и очередь, но в коде от них не зависит, а адаптеры инфраструктуры зависят от портов прикладного слоя. Поэтому все 16 тестов и `demo.py` выполняют тот же код службы без PostgreSQL, S3, RabbitMQ и сервиса распознавания. Вместо них подставляются реализации из `infrastructure/memory.py`, а `today` подменяется фиксированной датой. Смена поставщика распознавания (п. 6.4) — это новый класс и одна строка в `bootstrap.py`.

---

## 6. Дополнительные принципы разработки

### 6.1 BDUF — масштабное проектирование прежде всего

**Что это:** Полное и подробное проектирование системы до начала программирования: все модули, интерфейсы и данные описываются заранее, а реализация лишь следует проекту.

**Применимость в проекте:** Часть проектирования здесь действительно выгодно сделать заранее: это решения, которые дорого менять после запуска. Таких решений три: схема БД (данные арендаторов хранятся 3 года, A-10), очередь рассылки с соблюдением лимитов Telegram (NFR-01, NFR-02) и разграничение доступа по 152-ФЗ (NFR-03). Они уже зафиксированы в ЛР-1–ЛР-3. Но детально проектировать все 18 FR заранее нет смысла. Требования к распознаванию, набор правил проверки показаний и шаблоны процессов для коммерческих объектов уточнятся только после первых пользователей. Проект ведёт один разработчик, и бот можно обновить за минуты.

**Заключение:** **отклоняем** BDUF в чистом виде. Применяем ограниченный вариант («достаточное проектирование заранее»): заранее проектируются только дорогие для изменения решения (модель данных, контейнеры, контракты портов), а остальное уточняется по ходу разработки.

### 6.2 SoC — разделение ответственности

**Что это:** Программа делится на части так, чтобы каждая решала отдельную задачу и как можно меньше знала о задачах других.

**Применимость в проекте:** Принцип заложен на всех уровнях. В контейнерах (ЛР-2) ответы пользователю, планирование напоминаний и отправка с ограничением скорости разнесены по Bot Backend, Reminder Scheduler и Notification Worker. В коде (эта работа) Telegram известен только обработчикам (A-12), правила и расчёты — только домену, SQL — только репозиториям. Для ВКР это особенно важно: в описании предметной области кроме бота упоминается веб-панель арендодателя. Её можно добавить как ещё один контроллер (например, HTTP-API для React) поверх той же `MeterReadingService`, не трогая домен и хранилище.

**Заключение:** **применяем.** Это основа архитектуры: благодаря SoC работают SRP, DIP и тестирование без внешних сервисов, и система сможет получить второй интерфейс без переписывания логики.

### 6.3 MVP — минимально жизнеспособный продукт

**Что это:** Первая версия с минимальным набором функций, достаточным, чтобы реальные пользователи получили пользу, а разработчик — проверку главной гипотезы продукта.

**Применимость в проекте:** Главная гипотеза сервиса: арендатор будет передавать показания и чеки через бота, а не в личной переписке, если бот сам напоминает о сроках. Для её проверки достаточно требований с приоритетом Must из ЛР-1: объект, приглашение, напоминания, чек, подтверждение, показания **с ручным вводом** и расчёт суммы (FR-01, FR-03…FR-09, FR-11, FR-12). Распознавание по фото (FR-10, Should), сводка, отчёт XLSX и подписка (FR-14, FR-16, FR-18) в MVP не входят. Сценарий UC-08 из этой работы уже готов к такому урезанию: при выключенном распознавателе `FakeRecognizer({})` бот просто просит ввести число, и остальной код не меняется. Метрика MVP — доля арендаторов, передавших показания через бота до срока, на 3–5 знакомых арендодателях.

**Заключение:** **применяем.** Порядок разработки — сначала Must-требования, затем FR-10 и отчёты по результатам использования.

### 6.4 PoC — доказательство концепции

**Что это:** Небольшой эксперимент, который до полноценной разработки проверяет, реализуема ли технически рискованная идея.

**Применимость в проекте:** Большинство технологий проекта (aiogram, PostgreSQL, RabbitMQ, S3) давно проверены и в PoC не нуждаются. Исключение — распознавание показаний по фото (FR-10). NFR-04 требует не меньше 90 % верных распознаваний на выборке из 200 фото за время до 5 с, и заранее неизвестно, достигает ли этого хоть один доступный вариант. PoC — отдельный скрипт вне кода бота. Он прогоняет 200 размеченных фото (вода, электричество, газ; механические и электронные счётчики) через 2–3 кандидата (облачный OCR и собственная модель) и считает точность, время ответа и долю случаев с низкой уверенностью. Порт `MeterRecognizer` из п. 5.6 позволяет подключить победителя без изменений в службе.

**Заключение:** **применяем точечно — только для FR-10.** Результат PoC решает, войдёт ли распознавание в версию после MVP и какой порог уверенности (`min_confidence`, сейчас 0,8) взять. Если ни один вариант не наберёт 90 %, функция остаётся в режиме «фото как приложение + ручной ввод».
