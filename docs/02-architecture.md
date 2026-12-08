# 2. Архитектура и схема проекта

## 2.1. Архитектурные принципы

1. **Python/Django — единый backend-стек.** Модульный монолит для домена; отдельно масштабируются медиа, ГИС/тайлы и фоновые задачи.
2. **React + OpenLayers.** Базовые слои — НИПД MapServer и maps.by WMTS; векторные слои — свои, из PostGIS/MVT.
3. **PostgreSQL + PostGIS.** Геометрии, пространственные индексы, MVT, отчёты.
4. **S3/MinIO по умолчанию, NFS через адаптер.** Один интерфейс хранилища, переключение конфигурацией.
5. **Локальная авторизация сейчас.** МСИ/ЕГР/2FA — будущие расширения, не ломающие модель пользователя.
6. **Без ЭЦП сейчас.** Утверждение документа — аудируемое действие; PDF + QR; `signature` — future extension.
7. **Файлы не идут через API целиком.** S3 — presigned multipart; NFS — chunked upload с докачкой.
8. **Безопасность карты — на сервере.** Клиент не получает скрытые объекты; фильтрация в MVT/тайлах.
9. **Аудит с первого дня.** Каждое действие с документами, материалами и картой фиксируется.
10. **Без платежей и импорта.** Не входят в текущий этап.

## 2.2. C4-контекст

```mermaid
flowchart TB
    subgraph USERS["Пользователи"]
        A["Заявитель<br/>юрлицо / ИП"]
        O["Офицер Конторы"]
        H["Начальник Конторы"]
        C["Комиссия<br/>Контора + Госкомимущество"]
        B["Специалист<br/>ГП «Белгеодезия»"]
        ADM["Администратор"]
        AUD["Аудитор"]
    end

    P(("Платформа АФС<br/>React + OpenLayers<br/>Django"))

    subgraph EXT["Внешние системы"]
        MAIL["Email / SMS<br/>уведомления"]
        MAPSRC["Базовые карты<br/>НИПД MapServer · maps.by WMTS"]
        TOPO["Топографы /<br/>Белгеодезия"]
    end

    A --> P
    O --> P
    H --> P
    C --> P
    B --> P
    ADM --> P
    AUD --> P
    P --> MAIL
    MAPSRC --> P
    P --> TOPO
```

> МСИ, ЕГР, ЭЦП и платежи в текущую схему не входят. Точки расширения описаны в разделе 2.15.

## 2.3. C4-контейнеры

```mermaid
flowchart TB
    subgraph CLIENTS["Клиенты"]
        WEB["React SPA<br/>TypeScript + OpenLayers"]
        PWA["PWA / адаптивный web<br/>мобильный сценарий"]
    end

    NGX["Nginx<br/>статика · reverse proxy · тайлы"]
    API["Django<br/>модульный монолит"]
    WORKER["Celery worker<br/>scan · preview · PDF · notify"]
    TILES["Tile service<br/>MVT из PostGIS<br/>+ статические тайлы"]

    subgraph DATA["Данные"]
        PG[("PostgreSQL 16<br/>+ PostGIS")]
        REDIS[("Redis<br/>cache + broker")]
        STORAGE[("S3 / MinIO<br/>NFS — адаптер")]
    end

    WEB --> NGX
    PWA --> NGX
    NGX --> API
    NGX --> TILES
    NGX --> WEB
    API --> PG
    API --> REDIS
    API --> STORAGE
    API --> WORKER
    TILES --> PG
    TILES --> STORAGE
    WORKER --> PG
    WORKER --> STORAGE
    WORKER --> REDIS
```

## 2.4. Схема компонентов

```mermaid
flowchart LR
    subgraph FE["Frontend · React"]
        FE1["Login"]
        FE2["Application Wizard"]
        FE3["OpenLayers Map"]
        FE4["Upload Manager"]
        FE5["Review Workspace"]
        FE6["Documents & QR"]
        FE7["Reports"]
        FE8["Admin"]
    end

    subgraph BE["Backend · Django"]
        B1["Auth"]
        B2["Users & Roles"]
        B3["Applications"]
        B4["Workflow & SLA"]
        B5["Documents & Approval"]
        B6["GIS & Tiles"]
        B7["Media & Storage"]
        B8["Review & Commission"]
        B9["Reports"]
        B10["Notifications"]
        B11["Audit"]
        B12["Admin & Dictionaries"]
    end

    subgraph INFRA["Infrastructure"]
        D1[("PostgreSQL<br/>PostGIS")]
        D2[("S3 / NFS")]
        D3[("Redis")]
    end

    FE1 --> B1
    FE2 --> B3
    FE3 --> B6
    FE4 --> B7
    FE5 --> B8
    FE6 --> B5
    FE7 --> B9
    FE8 --> B12

    B1 --> B2
    B2 --> D1
    B3 --> B4
    B3 --> D1
    B4 --> D3
    B5 --> D1
    B5 --> D2
    B6 --> D1
    B6 --> D2
    B7 --> D1
    B7 --> D2
    B8 --> D1
    B8 --> D2
    B9 --> D1
    B10 --> D3
    B11 --> D1
    B12 --> D1
```

### Ответственность компонентов

| Компонент | Ответственность | Ключевые интерфейсы |
|---|---|---|
| `Login` | Вход по логину/паролю, выход, смена пароля, ошибки | REST, JWT/cookie |
| `Application Wizard` | Пошаговое заявление, валидация, черновик, файлы | REST, JSON Schema |
| `OpenLayers Map` | Полигон, измерения, слои, масштабы, ограничения | XYZ/WMS/MVT, REST |
| `Upload Manager` | Докачка, прогресс, checksum, возобновление | S3 multipart / chunked REST |
| `Review Workspace` | Синхронный просмотр карты и медиа, аннотации, решение | REST, SSE/WebSocket |
| `Documents & QR` | Список документов, утверждение, проверка QR | REST, PDF |
| `Reports` | Дашборды и выгрузки | REST, CSV/XLSX/PDF |
| `Admin` | Пользователи, роли, справочники, шаблоны, SLA, слои | REST |
| `Auth` | Аутентификация, JWT/сессии, пароли, блокировки | REST, JWT |
| `Users & Roles` | Пользователи, организации, роли, RBAC/ABAC | REST |
| `Applications` | CRUD заявлений, реестр, поиск, SLA, история | REST, события |
| `Workflow & SLA` | Статусная модель, задачи, таймеры, эскалации | state machine |
| `Documents & Approval` | Шаблоны, PDF, QR, маршрут утверждения, аудит | REST, PDF |
| `GIS & Tiles` | Слои, MVT, полигоны, маскирование, экспорт, версии | MVT, WMS, REST |
| `Media & Storage` | Загрузка, S3/NFS, MIME/размер, превью, метаданные | S3, REST, очередь |
| `Review & Commission` | Проверка, аннотации, протокол, голосование, акт | REST, события |
| `Reports` | Витрины, агрегаты, регламентные отчёты | SQL, REST |
| `Notifications` | Email/SMS/push, шаблоны, журнал доставки | SMTP, API |
| `Audit` | Неизменяемый журнал действий и доступа | REST, WORM |
| `Admin & Dictionaries` | Справочники, шаблоны, квоты, флаги | REST |

## 2.5. Модель данных (ERD)

```mermaid
erDiagram
    ORGANIZATION ||--o{ USER : employs
    ORGANIZATION ||--o{ APPLICATION : submits
    USER ||--o{ APPLICATION : creates
    USER }o--o{ ROLE : has
    ROLE }o--o{ PRIVILEGE : includes

    APPLICATION ||--|{ APPLICATION_AREA : contains
    APPLICATION ||--o{ ATTACHMENT : has
    APPLICATION ||--o{ STATUS_HISTORY : logs
    APPLICATION ||--o| PERMISSION : produces
    APPLICATION ||--o{ MATERIAL_BATCH : has
    APPLICATION ||--o| REVIEW : has
    APPLICATION ||--o{ NOTIFICATION : triggers

    PERMISSION ||--o{ DOCUMENT : generates
    MATERIAL_BATCH ||--o{ MATERIAL_FILE : contains
    REVIEW ||--o{ ANNOTATION : contains
    REVIEW ||--o| CONTROL_ACT : produces

    CONTROL_ACT ||--o{ DOCUMENT_APPROVAL : approved_by
    CONTROL_ACT ||--o{ COMMISSION_VOTE : voted
    COMMISSION ||--o{ COMMISSION_MEMBER : consists_of
    COMMISSION ||--o{ COMMISSION_VOTE : conducts

    DOCUMENT ||--o{ DOCUMENT_APPROVAL : approved_by
    DOCUMENT ||--o| QR_TOKEN : has
    SENSITIVE_OBJECT }o--|| MAP_LAYER : belongs_to
    USER ||--o{ AUDIT_EVENT : performs

    USER {
        uuid id PK
        string username UK
        string password_hash
        string full_name
        string email
        string phone
        uuid organization_id FK
        boolean is_active
        boolean must_change_password
        datetime last_login_at
    }

    APPLICATION {
        uuid id PK
        string registry_number UK
        uuid organization_id FK
        uuid applicant_id FK
        string status
        datetime submitted_at
        datetime sla_deadline
        decimal area_ha
        string purpose
        date valid_from
        date valid_to
        string aircraft_type
        string aircraft_reg_number
        string contact_email
        string contact_phone
        boolean consent_pd
    }

    APPLICATION_AREA {
        uuid id PK
        uuid application_id FK
        geometry geom
        string crs
        decimal area_ha
        decimal perimeter_km
        string source
    }

    PERMISSION {
        uuid id PK
        string number UK
        uuid application_id FK
        string status
        date valid_from
        date valid_to
        string conditions
        uuid approved_by FK
        datetime approved_at
        string pdf_path
        string qr_token
    }

    MATERIAL_BATCH {
        uuid id PK
        uuid application_id FK
        string status
        bigint total_bytes
        int file_count
        string upload_id
        datetime uploaded_at
        string checksum
    }

    MATERIAL_FILE {
        uuid id PK
        uuid batch_id FK
        string filename
        string mime_type
        bigint size_bytes
        string storage_backend
        string storage_key
        string sha256
        string scan_status
        json metadata
    }

    REVIEW {
        uuid id PK
        uuid application_id FK
        string status
        uuid reviewer_id FK
        datetime started_at
        datetime completed_at
        string conclusion
    }

    ANNOTATION {
        uuid id PK
        uuid review_id FK
        uuid file_id FK
        string type
        geometry geom
        decimal time_offset_sec
        string category
        string comment
        boolean excluded
    }

    CONTROL_ACT {
        uuid id PK
        string number UK
        uuid review_id FK
        string status
        string pdf_path
        string qr_token
        datetime approved_at
    }

    DOCUMENT_APPROVAL {
        uuid id PK
        uuid document_id FK
        uuid user_id FK
        string role_code
        string decision
        string comment
        string ip_address
        datetime created_at
    }

    SENSITIVE_OBJECT {
        uuid id PK
        string name
        string category
        string secrecy_level
        geometry geom
        int min_scale
        boolean active
    }
```

### Правила данных

- Все сущности — UUID, `created_at`, `updated_at`, `created_by`, `version` (оптимистичная блокировка), мягкое удаление.
- `USER.username` уникален; `password_hash` — Argon2id; `must_change_password` для seed-аккаунтов.
- Геометрия хранится в EPSG:4326, отображение — EPSG:3857, измерения — в подходящей локальной проекции.
- Полигон заявки валидируется: замкнутость, площадь, пересечение с границей РБ, пересечение с запретными зонами.
- Материалы — immutable после приёмки; checksum SHA-256; `storage_backend` = `nfs|s3`.
- Документы — PDF (при необходимости PDF/A), QR-токен; утверждение — запись в `DOCUMENT_APPROVAL`.
- Персональные данные — минимизация, шифрование полей, срок хранения, согласие.
- Аудит — append-only, WORM, отдельный retention (не менее 5 лет).
- `DOCUMENT_APPROVAL` — текущая замена ЭЦП; в будущем рядом появляется `SIGNATURE` без изменения модели документа.

## 2.6. Ключевой сценарий: заявление → разрешение

```mermaid
sequenceDiagram
    autonumber
    actor A as Заявитель
    participant UI as React / OpenLayers
    participant API as Django
    participant GIS as GIS Service
    participant WF as Workflow
    participant DOC as Documents
    participant NT as Notification

    A->>UI: Логин / пароль
    UI->>API: POST /auth/login
    API-->>UI: JWT / cookie
    A->>UI: Заполняет заявление
    UI->>GIS: Проверить полигон и ограничения
    GIS-->>UI: Площадь, пересечения, предупреждения
    UI->>API: Сохранить черновик
    API-->>UI: Черновик
    A->>UI: Отправить заявление
    UI->>API: Submit
    API->>WF: Запустить процесс и SLA
    API->>DOC: Сформировать проект разрешения
    DOC-->>WF: PDF + QR
    WF->>API: Утверждение начальником
    API->>DOC: Зафиксировать approval и пересобрать PDF
    DOC-->>API: PDF + QR
    API->>NT: Уведомить заявителя
    NT-->>A: Email + ссылка в ЛК
```

## 2.7. Ключевой сценарий: материалы → акт

```mermaid
sequenceDiagram
    autonumber
    actor A as Заявитель
    participant API as Django
    participant ST as S3 / NFS
    participant Q as Redis / Celery
    participant SC as Scanner
    participant REV as Review
    participant COM as Комиссия
    participant DOC as Documents

    A->>API: Начать загрузку материалов
    API->>ST: Создать upload / multipart
    API-->>A: UploadId / chunk URLs
    loop Части файлов
        A->>ST: PUT part / chunk
    end
    A->>API: Завершить загрузку + checksums
    API->>ST: Complete / verify
    API->>Q: material.uploaded
    Q->>SC: Проверить антивирусом и метаданные
    SC->>Q: material.scanned
    Q->>REV: Создать задачу просмотра
    REV->>COM: Назначить проверяющих
    COM->>REV: Аннотации, исключения, решение
    REV->>DOC: Проект акта и протокола
    DOC->>API: Утверждение комиссией
    API-->>A: Акт PDF + QR
```

## 2.8. Процессная схема

```mermaid
flowchart TD
    S["Пользователь входит<br/>логин + пароль"] --> A["Заявитель создаёт заявление<br/>данные + полигон + файлы"]
    A --> B["Регистрация<br/>номер + SLA"]
    B --> C{"Проверка офицером"}
    C -->|Нужны правки| D["Возврат на доработку"]
    D --> A
    C -->|Отказ| E["Отказ с основанием"]
    C -->|Одобрено| F["Проект разрешения"]
    F --> G["Утверждение начальником<br/>запись в аудите"]
    G --> H["Разрешение выдано<br/>PDF + QR + email"]
    H --> I["Выполнение АФС"]
    I --> J["Загрузка материалов<br/>1 ГБ – 2,5 ТБ"]
    J --> K{"Контрольный просмотр"}
    K -->|Брак / неполнота| L["Возврат материалов"]
    L --> J
    K -->|Принято| M["Проект акта"]
    M --> N["Комиссия<br/>Контора + Госкомимущество"]
    N --> O["Утверждение акта<br/>голосование + аудит"]
    O --> P["Передача топографам<br/>обновление карты"]
    P --> Q["Завершение<br/>архив 5 лет"]
```

## 2.9. Деплой

```mermaid
flowchart TB
    subgraph DC["ЦОД на территории РБ"]
        subgraph APP["Прикладной контур"]
            NGX["Nginx<br/>WAF / TLS / статика"]
            API["Django<br/>app"]
            WORKER["Celery worker"]
            TILES["Tile service<br/>MVT + static"]
        end
        PG[("PostgreSQL 16<br/>PostGIS")]
        REDIS[("Redis")]
        STORAGE[("S3 / MinIO<br/>NFS — адаптер")]
        BACKUP[("Backup")]
    end

    U["Пользователи"] --> NGX
    NGX --> API
    NGX --> TILES
    API --> PG
    API --> REDIS
    API --> STORAGE
    API --> WORKER
    WORKER --> PG
    WORKER --> STORAGE
    TILES --> PG
    TILES --> STORAGE
    PG --> BACKUP
    STORAGE --> BACKUP
```

Для текущего этапа достаточно **Docker Compose** на одном сервере с резервным копированием. Для промышленной эксплуатации — Kubernetes/HA, реплика PostgreSQL, отказоустойчивое хранилище.

## 2.10. Рекомендуемый стек

| Слой | Технологии | Почему |
|---|---|---|
| Backend | Python 3.12+, Django, Django REST Framework, Celery | Быстрая разработка, единый язык с ГИС-скриптами |
| Auth | Django auth + Argon2, роли в БД | Простая локальная auth без внешнего IdP |
| Frontend | React 18+, TypeScript, Vite, TanStack Query, Ant Design | Зрелая экосистема, быстрый UI |
| Карта | OpenLayers 10 | Прямая работа с XYZ/WMS/MVT, без внешних провайдеров |
| БД | PostgreSQL 16 + PostGIS 3.4 | Геометрии, MVT, пространственные индексы |
| MVT | Django + `ST_AsMVT` + Nginx | Собственные векторные тайлы без Java-серверов |
| Базовые карты | НИПД MapServer XYZ + maps.by WMTS | Готовые картографические подложки |
| COG/GeoTIFF | `titiler` (опционально) | Динамическая отдача растров, если нужно |
| Хранилище | S3/MinIO по умолчанию, NFS через `StorageBackend` | Лучший вариант для 2,5 ТБ; NFS — локальный резерв |
| Очередь | Celery + Redis | Фоновые задачи, retry, привычный стек |
| PDF | ReportLab, `qrcode` | PDF и QR без ЭЦП; кириллица через Arial/DejaVu |
| Антивирус | Позже | Сейчас — проверка MIME, размера и checksum |
| Деплой | Docker Compose (текущий этап), Kubernetes — позже | Простой старт, масштабирование позже |
| Наблюдаемость | Prometheus, Grafana, Loki (опционально) | Метрики, логи, алерты |
| Тесты | Django TestCase, DRF APITestCase, Playwright (позже) | Функциональность; E2E и нагрузка — следующий шаг |

## 2.11. Структура репозитория

```text
afs-platform/
├─ backend/
│  ├─ manage.py
│  ├─ config/               # settings, urls, wsgi
│  ├─ apps/
│  │  ├─ accounts/          # организации, пользователи, роли, seed
│  │  ├─ applications/      # заявления, статусы, нумерация
│  │  ├─ documents/         # PDF, QR, утверждения
│  │  ├─ materials/         # S3 multipart, файлы, Celery-задачи
│  │  └─ common/            # аудит, права, общие утилиты
│  ├─ requirements.txt
│  └─ Dockerfile
├─ frontend/
│  ├─ src/
│  │  ├─ pages/             # login, реестр, заявление, проверка QR
│  │  ├─ components/        # layout, карта OpenLayers
│  │  ├─ api.ts             # клиент API + CSRF
│  │  ├─ auth.tsx           # контекст авторизации
│  │  └─ types.ts
│  ├─ nginx.conf
│  └─ Dockerfile
├─ docs/
│  ├─ 01-analysis.md
│  ├─ 02-architecture.md
│  ├─ 03-development-prompt.md
│  ├─ 04-implementation.md
│  └─ schema.html
├─ docker-compose.yml
├─ .env.example
└─ README.md
```

## 2.12. Матрица прав

| Функция | Заявитель | Офицер | Начальник | Комиссия | Белгеодезия | Админ | Рецензент | Аудитор |
|---|---|---|---|---|---|---|---|---|
| Вход по логину/паролю | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Подать заявление | ✅ | — | — | — | — | — | — | — |
| Видеть свои заявления | ✅ | ✅ | ✅ | ✅ | — | ✅ | — | — |
| Видеть все заявления | — | ✅ | ✅ | ✅ | — | ✅ | ✅ | ✅ |
| Вести реестр | — | ✅ | ✅ | — | — | ✅ | — | — |
| Готовить разрешение | — | ✅ | ✅ | — | — | — | — | — |
| Утверждать разрешение | — | — | ✅ | — | — | — | — | — |
| Загружать материалы | ✅ | — | — | — | — | — | — | — |
| Проверять материалы | — | ✅ | ✅ | ✅ | — | — | ✅ | — |
| Готовить акт | — | ✅ | — | — | — | — | — | — |
| Голосовать комиссией | — | — | — | ✅ | — | — | — | — |
| Утверждать акт | — | — | ✅ | ✅ | — | — | — | — |
| Карта: просмотр | ✅ огр. | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — |
| Карта: полигон | ✅ | ✅ | ✅ | — | — | — | ✅ | — |
| Карта: измерения | ✅ огр. | ✅ | ✅ | ✅ | ✅ | — | — | — |
| Карта: экспорт | — | ✅ | ✅ | — | ✅ | — | — | — |
| Карта: обновление | — | ✅ | — | — | ✅ | — | — | — |
| Пользователи и роли | — | — | — | — | — | ✅ | — | — |
| Отчёты | — | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Аудит | — | — | — | — | — | ✅ | — | ✅ |

## 2.13. Безопасность

- **Аутентификация:** логин + пароль; Argon2id; Django session cookie + CSRF; блокировка после неудачных попыток; rate limit.
- **Демо-режим:** `DEMO_MODE=true` включает seed-аккаунты; в production — выключен, пароли меняются, политика усиливается.
- **Авторизация:** RBAC + ABAC: роль, организация, владелец заявки, членство в комиссии, уровень секретности, максимальный масштаб карты.
- **Пароли:** длина, сложность, история, срок; `user123` — только для dev/demo.
- **Шифрование:** TLS; шифрование at rest на уровне БД/диска/бакета; секреты — вне репозитория.
- **Файлы:** проверка MIME, размера и checksum, лимиты, короткоживущие ссылки; антивирус — позже.
- **Карта:** серверное маскирование, водяные знаки, запрет выгрузки без права, журналирование экспорта.
- **Документы:** PDF + QR; утверждение — `DOCUMENT_APPROVAL`; ЭЦП отсутствует, юридическая значимость ограничена.
- **Аудит:** append-only, WORM, отдельное хранение, поиск, экспорт.
- **SDLC:** threat model, SAST, DAST, SCA, secret scanning, пентест перед приёмкой.
- **Будущее:** МСИ/ЕГР/2FA/ЭЦП/сертифицированные ОАЦ средства — отдельный этап.

## 2.14. Нефункциональные требования

| Категория | Требование |
|---|---|
| Доступность | 99,5% |
| API p95 | ≤ 500 мс для типовых операций |
| Карта | p95 ≤ 300 мс на тайл; поиск ≤ 1 с |
| Загрузка | Resumable, до 2,5 ТБ на заявку, ≥ 20 одновременных сессий |
| Пользователи | 300+ зарегистрированных, 100+ одновременных |
| Хранение | S3/MinIO (NFS-адаптер), горизонтальное масштабирование до ПБ; hot/cold |
| RPO / RTO | RPO ≤ 15 мин, RTO ≤ 4 ч |
| Хранение данных | 5 лет + legal hold |
| Браузеры | Последние 2 версии Chrome/Edge/Firefox/Safari |
| Мобильные | PWA/адаптивный web; нативное — позже |
| Локализация | Русский; белорусский — при необходимости |
| Доступность UI | WCAG 2.1 AA |
| Наблюдаемость | Метрики, логи, алерты, health checks |
| API | OpenAPI 3.1, версионирование, идемпотентность, rate limit |

## 2.15. Ограничения текущего этапа и будущие расширения

### Сейчас

- локальная auth, без МСИ/ЕГР/2FA;
- без ЭЦП: утверждение через `DOCUMENT_APPROVAL`;
- без платежей;
- без импорта книги учёта;
- Python/Django, React/OpenLayers, PostgreSQL/PostGIS, S3/MinIO (NFS-адаптер);
- базовые карты НИПД/maps.by + собственные векторные MVT из PostGIS;
- PWA/адаптивный web.

### Позже

| Расширение | Точка входа |
|---|---|
| МСИ | `AuthProvider` / внешний IdP, поле `identity_provider` |
| ЕГР | `EgrClient`, проверка УНП, кэш |
| 2FA | `User.mfa_enabled`, TOTP/SMS |
| ЭЦП | `Signature` рядом с `DocumentApproval`, без изменения документа |
| Платежи | отдельный модуль billing, не влияет на ядро |
| Мобильное приложение | отдельный клиент к тому же API |
| Импорт | отдельный ETL, не влияет на модель |

## 2.16. План поставки

| Фаза | Срок | Результат |
|---|---|---|
| 0. Discovery и уточнения | дек 2026 — янв 2027 | Ответы на вопросы, UX, архитектура, backlog |
| 1. Фундамент и auth | фев — мар 2027 | Репозиторий, CI/CD, Docker, локальная auth, роли, seed, аудит |
| 2. Заявления и карта | мар — май 2027 | Мастер, OpenLayers, полигон, реестр, SLA |
| 3. Документы и утверждение | май — июн 2027 | PDF, QR, маршрут утверждения, выдача |
| 4. Материалы и хранилище | июн — авг 2027 | S3/MinIO, NFS-адаптер, докачка, MIME/checksum, превью, квоты |
| 5. Проверка и комиссия | авг — окт 2027 | Рабочее место, аннотации, акт, голосование |
| 6. ГИС и своя карта | фев — сен 2027 | Тайлы, слои, масштабы, маскирование, экспорт |
| 7. Отчёты, админка, уведомления | сен — окт 2027 | Дашборды, выгрузки, справочники |
| 8. Пилот и приёмка | окт — дек 2027 | Пилот, нагрузка, пентест, приёмка |
| 9. Поддержка | дек 2027 — дек 2028 | Гарантия 12 мес. |



