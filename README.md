# System Monitor

Веб-приложение на Flask для мониторинга ресурсов операционной системы.
Сейчас поддерживается **macOS**, архитектура подготовлена для добавления
Linux и Windows без изменений в API, сервисах и интерфейсе.

## Возможности

- загрузка CPU: общая, по каждому ядру, частота, load average;
- оперативная память и swap;
- использование диска по всем значимым томам и скорость дискового I/O;
- 10 самых нагруженных процессов (CPU, RAM, RSS, пользователь);
- автообновление интерфейса без перезагрузки страницы;
- JSON API для интеграций;
- вход в систему и защита дашборда/API от анонимного доступа;
- раздел управления учётными записями (роли `admin` и `viewer`);
- смена пароля и удаление пользователей администратором.

## Учётные записи

При первом запуске в базе создаётся администратор:

| Логин   | Пароль  |
|---------|---------|
| `admin` | `admin` |

> Смените пароль по умолчанию сразу после первого входа: раздел
> **«Пользователи»** → «Новый пароль». Логин и пароль начального
> администратора задаются переменными `DEFAULT_ADMIN_USERNAME` и
> `DEFAULT_ADMIN_PASSWORD`; они применяются только при создании учётной записи,
> существующий пароль не перезаписывается.

Роли:

- **Администратор** — видит дашборд, API и раздел «Пользователи»;
- **Наблюдатель** — видит только дашборд и API.

Пароли хранятся только в виде хешей (PBKDF2-SHA256), HTML-формы защищены
CSRF-токенами, а сессионные cookie помечены `HttpOnly` и `SameSite=Lax`.


## Быстрый старт

Требуется Python 3.9+ (рекомендуется 3.11+).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

Откройте <http://127.0.0.1:5000>. При первом запуске приложение создаст
`instance/monitor.db` и администратора `admin` / `admin`.

> `run.py` — точка входа для разработки. Пакет `app/` — имя приложения, поэтому
> отдельный файл `app.py` не используется (иначе конфликт имён пакета и модуля).
> Для production запускайте через WSGI-сервер, а не через `app.run()`.

### Production

```bash
pip install -r requirements.txt
gunicorn --workers 1 --threads 8 --bind 0.0.0.0:8000 "app:create_app('production')"
```

Один процесс с потоками рекомендуется потому, что снимки метрик кешируются в
памяти процесса. Для нескольких воркеров каждый соберёт свои данные.

## API

| Метод | Путь             | Доступ          | Описание                                |
|-------|------------------|-----------------|-----------------------------------------|
| GET   | `/login`         | анонимно        | Страница входа                           |
| POST  | `/login`         | анонимно        | Аутентификация                           |
| POST  | `/logout`        | авторизованные  | Выход из системы                         |
| GET   | `/`              | авторизованные  | Веб-дашборд                              |
| GET   | `/users/`        | только `admin`  | Список и форма создания учётных записей  |
| POST  | `/users/`        | только `admin`  | Создание учётной записи                  |
| POST  | `/users/<id>/password` | только `admin` | Смена пароля пользователя          |
| POST  | `/users/<id>/delete`   | только `admin` | Удаление пользователя              |
| GET   | `/api/v1/system` | авторизованные  | Полный снимок метрик                     |
| GET   | `/api/v1/health` | авторизованные  | Состояние сэмплера и актуальность данных |

Анонимный запрос к API возвращает `401` с JSON-телом `{"error", "message"}`.
HTML-страницы перенаправляют неавторизованного пользователя на `/login`.

Пример ответа `/api/v1/system` (сокращён):

```json
{
  "platform": "macos",
  "hostname": "MacBook-Pro",
  "collected_at": "2026-12-13T17:42:10.512345+00:00",
  "cpu": {
    "percent": 23.4,
    "per_core_percent": [12.0, 34.5],
    "physical_cores": 10,
    "logical_cores": 10,
    "frequency_mhz": 3200.0,
    "load_average": [2.1, 2.4, 2.6]
  },
  "memory": {
    "total_bytes": 17179869184,
    "used_bytes": 9663676416,
    "available_bytes": 7516192768,
    "percent": 56.2,
    "swap_total_bytes": 2147483648,
    "swap_used_bytes": 0,
    "swap_percent": 0.0
  },
  "disk": {
    "partitions": [],
    "total_bytes": 494384795648,
    "used_bytes": 240518168576,
    "free_bytes": 253866627072,
    "percent": 48.7,
    "io": {"read_bytes_per_sec": 0.0, "write_bytes_per_sec": 4096.0}
  },
  "processes": [
    {
      "pid": 1234,
      "name": "WindowServer",
      "user": "root",
      "cpu_percent": 12.5,
      "memory_percent": 1.8,
      "rss_bytes": 309329920
    }
  ]
}
```

## Конфигурация

Переменные окружения читаются из `.env` (см. `.env.example`):

| Переменная                | По умолчанию | Назначение                          |
|---------------------------|--------------|-------------------------------------|
| `APP_ENV`                 | `development`| `development` / `production` / `testing` |
| `SECRET_KEY`              | генерируется | Секрет Flask (обязателен в prod)    |
| `HOST`, `PORT`            | `127.0.0.1`, `5000` | Привязка dev-сервера         |
| `METRICS_REFRESH_SECONDS` | `2`          | Период фонового сэмплера            |
| `TOP_PROCESS_LIMIT`       | `10`         | Количество процессов в топе         |
| `LOG_LEVEL`               | `INFO`       | Уровень логирования                 |
| `DATABASE_URL`            | `sqlite:///instance/monitor.db` | Подключение SQLAlchemy |
| `DEFAULT_ADMIN_USERNAME`  | `admin`      | Логин начального администратора     |
| `DEFAULT_ADMIN_PASSWORD`  | `admin`      | Пароль начального администратора    |
| `PASSWORD_HASH_METHOD`    | `pbkdf2:sha256:600000` | Метод хеширования паролей  |

## Архитектура

```
run.py                      # точка входа, if __name__ == "__main__"
config.py                   # Dev / Prod / Testing конфигурации
app/
  __init__.py               # фабрика приложения, подключение blueprint'ов, bootstrap admin
  extensions.py             # db (SQLAlchemy) и login_manager
  models.py                 # User: роли, хеширование паролей
  security.py               # CSRF-токены для HTML-форм
  routes/
    auth.py                 # вход / выход
    dashboard.py            # HTML-дашборд
    users.py                # управление учётными записями (admin)
    api.py                  # JSON API /api/v1
  services/
    metrics.py              # фоновый сэмплер + кеш последнего снимка
    serialization.py        # dataclasses -> JSON
    users.py                # валидация и CRUD учётных записей
    system/
      base.py               # контракты: SystemCollector, dataclasses
      psutil_collector.py   # общая реализация CPU/RAM/Disk/Processes
      macos.py              # macOS-специфика (фильтрация томов)
      linux.py              # заготовка
      windows.py            # заготовка
      factory.py            # выбор коллектора по platform.system()
  templates/                # Jinja2: dashboard, auth, users, error
  static/                   # CSS и JS дашборда
tests/                      # pytest: API, auth, users, сервис, фабрика
```

Слои направлены вниз: `routes -> services -> models / system collectors`.
Коллектор ничего не знает о Flask, поэтому его легко тестировать и заменять.
Маршруты остаются тонкими: проверка прав и разбор формы — в route, правила
создания пользователей, валидация и ограничения — в `services/users.py`.

### Как добавить Linux или Windows

1. Реализуйте `collect()` в `app/services/system/linux.py` или `windows.py`
   (базовая логика уже есть в `PsutilCollector` — часто достаточно убрать
   заглушку и уточнить фильтр томов).
2. При необходимости переопределите `_is_relevant_partition` и добавьте
   платформенные метрики.
3. Фабрика уже зарегистрирована, маршруты, API и UI менять не нужно.

## Безопасность

- пароли хранятся только как PBKDF2-SHA256-хеши с индивидуальной солью;
- все изменяющие HTML-формы защищены CSRF-токеном из подписанной сессии;
- API и дашборд недоступны без входа, раздел пользователей — только `admin`;
- нельзя удалить собственную учётную запись или последнего администратора;
- в production задайте `SECRET_KEY`, включите HTTPS (cookie будут `Secure`) и
  смените пароль `admin` по умолчанию.

Схема БД создаётся автоматически через `db.create_all()` при старте. Для
дальнейшей эволюции схемы (новые поля, индексы) стоит подключить Alembic.

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```
