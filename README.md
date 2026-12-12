# bora. — BTS Fan Community

Лабораторная работа №4. Регистрация пользователя и модели разграничения доступа. Вариант 3 — RBAC.

Неофициальный учебный фан-форум BTS. Слоган: **Still with you**. Категории, темы, ответы и объявления администрации. Нет платежей, личных кабинетов, загрузки изображений, внешних новостных интеграций.

## Запуск

1. Распакуйте проект, откройте Docker Desktop (с интеграцией WSL, если работаете в WSL).
2. В терминале из корня проекта выполните:

```bash
# Только если .env отсутствует (например, после git clone):
python3 init_env.py
# Сборка и запуск:
docker compose up --build
```

При последующих запусках достаточно `docker compose up`. Alembic применяет миграции автоматически перед стартом FastAPI. PostgreSQL хранит данные в именованном томе. При первом запуске добавляются роли, права, демонстрационные аккаунты и темы (если DEMO_SEED=true).

- Сайт: http://localhost:8080
- Регистрация: http://localhost:8080/register
- Вход: http://localhost:8080/login
- Swagger: http://localhost:8080/api/docs
- Проверка сервера: http://localhost:8080/api/health

Остановка: `docker compose down`. Для просмотра логов: `docker compose logs backend`. Не выполняйте `docker compose down -v`, если хотите сохранить данные: эта команда удалит том БД.

## Демонстрационные аккаунты

| Логин | Роль |
|---|---|
| `user` | Пользователь |
| `moderator` | Модератор |
| `admin` | Администратор |

Пароль для всех демонстрационных аккаунтов указан в локальном `.env`, переменная `DEMO_PASSWORD`. Посмотреть его: `grep '^DEMO_PASSWORD=' .env`. Аккаунты создаются один раз; изменение переменной после первого запуска не меняет существующие пароли. Остальные демонстрационные авторы также имеют роль user. Демонстрационные темы — условные сообщения, а не реальные новости.

После входа администратором нажмите на логин `admin` в шапке для перехода в панель администратора. Кнопка «Выйти» отправляет POST /api/logout и очищает сессионную cookie. При самостоятельной регистрации назначается только `user`.

## Стек и структура

React 18, Vite, TypeScript, CSS; FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, argon2-cffi, SessionMiddleware, pytest; Docker Compose, nginx. Frontend обращается к относительным URL `/api/...`; nginx проксирует запросы к backend внутри сети Docker. База и API-порт не публикуются наружу.

```text
bora-forum/
├── backend/
│   ├── app/                 # API и бизнес-логика
│   │   ├── main.py           # маршруты FastAPI и JSON-логи
│   │   ├── models.py         # SQLAlchemy
│   │   ├── schemas.py        # валидация запросов
│   │   ├── security.py       # Argon2id, сессия, проверка прав
│   │   ├── config.py         # параметры окружения
│   │   ├── database.py       # подключения и сессии
│   │   └── seed.py           # роли, права, первоначальные данные
│   ├── alembic/              # миграция и настройки
│   ├── tests/                # pytest
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── public/images/bts-collage.webp
│   ├── src/
│   │   ├── main.tsx          # вход, регистрация, навигация
│   │   ├── Forum.tsx         # темы, сообщения, главная
│   │   ├── Admin.tsx         # пять разделов админки
│   │   ├── api.ts            # HTTP-запросы
│   │   └── style.css         # оформление
│   ├── package.json
│   ├── nginx.conf.template
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── init_env.py
├── CHECKLIST.md
└── VERIFICATION.md
```

Девять прикладных таблиц: `users` (id, login, password_hash, created_at, role_id), `roles`, `permissions`, `role_permissions`, `topics`, `messages`, `categories`, `announcements`, `moderation_events`. Alembic дополнительно создаёт техническую таблицу `alembic_version`. Восемь исходных категорий добавляются миграцией, далее администратор управляет ими через API. Удалять можно только пустые категории.

Связи: users → roles (many-to-one), roles ↔ permissions (many-to-many); users → topics/messages (one-to-many); topics → messages (one-to-many); categories → topics (one-to-many). Удаление темы каскадно удаляет её сообщения. Первое сообщение нельзя удалить отдельно. Каждый пользователь имеет ровно одну роль: `users.role_id` — обязательный внешний ключ на `roles.id`. Права берутся из этой роли.

## Обновление существующего проекта

Перед обновлением сделайте резервную копию базы, пока сервис `db` запущен, затем остановите проект:

```bash
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > bora-backup.sql
docker compose down
```

Сохраните существующий `.env`, имя Docker-проекта и том PostgreSQL. Замените исходники файлами полного архива, удалите устаревшие `backend/app/asgi.py`, `catalog.py`, `logging_config.py` и старые тесты, если копируете поверх старого проекта. Запустите `docker compose up --build` (без `-v`).

Миграция `a2c91f44b103` добавляет `users.role_id`, переносит существующие назначения и удаляет `user_roles`. Пользователь без роли получает `user`, при нескольких ролях сохраняется старшая: admin > moderator > user. Остальные данные не меняются. Откат миграции восстанавливает только выбранную роль, а не отброшенные дополнительные роли. После обновления войдите заново: старые JWT больше не используются. Параметр `TOKEN_MINUTES` заменён на `SESSION_MINUTES` (по умолчанию 60 минут).

Панель администратора открывается по логину в шапке. В ней пять вкладок: пользователи, категории, объявления, журнал действий, статистика. Объявления появляются над категориями на главной странице у всех посетителей. Журнал содержит дату, логин и роли исполнителя, тип удаления, идентификаторы и название темы, автора удалённого объекта; содержимое удалённых сообщений и пароли не записываются. Удаление и запись события выполняются одной транзакцией. Статистика считает аккаунты, темы, сообщения (включая первые сообщения тем), категории, объявления, события модерации и число пользователей каждой роли. Каждый пользователь учитывается ровно в одной роли. Исторический журнал сохраняет прежние записи, включая список ролей, если их было несколько.

## Модель RBAC

Права хранятся в `permissions` и связываются с ролями через `role_permissions`. При защищённом запросе сервер проверяет подпись сессионной cookie, получает ID пользователя, читает его роль и права из БД. Cookie содержит ID пользователя, а не роль. Для собственных сообщений дополнительно проверяется `author_id`. На frontend доступность действий определяется полученными от API правами, но сервер проверяет их независимо.

| Действие | Гость | user | moderator | admin |
|---|:---:|:---:|:---:|:---:|
| Чтение тем и сообщений | + | + | + | + |
| Создание темы | — | + | + | + |
| Публикация ответа | — | + | + | + |
| Изменение своих сообщений | — | + | + | + |
| Удаление своих ответов | — | + | + | + |
| Изменение чужих сообщений | — | — | — | — |
| Удаление чужих ответов | — | — | + | + |
| Удаление темы целиком | — | — | + | + |
| Просмотр пользователей, назначение роли | — | — | — | + |
| Управление категориями | — | — | — | + |
| Публикация и управление объявлениями | — | — | — | + |
| Чтение объявлений | + | + | + | + |
| Журнал действий и статистика | — | — | — | + |

Гость — неавторизованный посетитель, а не роль БД. Нельзя снимать собственную роль администратора. Идентификатор первого сообщения защищён от отдельного удаления для всех ролей.

## API

Все пути начинаются с `/api`. Защищённые запросы требуют сессионную cookie `bora_session`. Изменяющие запросы требуют точный допустимый заголовок `Origin`, включая запросы входа и регистрации.

| Метод и путь | Назначение | Права |
|---|---|---|
| GET /health | Проверка БД | Все |
| POST /register | Регистрация | Все |
| POST /login | Вход | Все |
| POST /logout | Выход, очистка cookie | Все |
| GET /me | Логин, роль, права | Авторизованные |
| GET /categories | Категории | Все |
| GET /topics?category=music | Список тем (фильтр необязателен) | Все |
| GET /topics/{id} | Тема с сообщениями | Все |
| POST /topics | Создать тему | topic:create |
| POST /topics/{id}/messages | Ответить | message:create |
| PUT /messages/{id} | Изменить сообщение | message:edit_own |
| DELETE /messages/{id} | Удалить ответ | message:delete_own / message:delete_any |
| DELETE /topics/{id} | Удалить тему | topic:delete |
| GET /users | Список пользователей | user:read |
| PUT /users/{id}/role | Назначить роль | user:roles |
| POST /categories | Создать категорию | category:manage |
| PUT /categories/{id} | Изменить категорию | category:manage |
| DELETE /categories/{id} | Удалить пустую категорию | category:manage |
| GET /announcements | Публичные объявления | Все |
| POST /announcements | Опубликовать объявление | announcement:manage |
| PUT /announcements/{id} | Изменить объявление | announcement:manage |
| DELETE /announcements/{id} | Удалить объявление | announcement:manage |
| GET /audit | Журнал удалений | audit:read |
| GET /stats | Счётчики и роли | stats:read |

Статусы: 200 — успешно, 201 — создано, 401 — нет действительной аутентификации, 403 — недостаточно прав, 404 — ресурс не найден, 409 — конфликт (занятый логин, категория с темами, попытка удалить первое сообщение), 422 — ошибка валидации.

### Примеры curl (Bash/WSL)

```bash
BASE=http://localhost:8080/api
ORIGIN=http://localhost:8080
# Для изменяющих запросов передаём Origin; для JSON — Content-Type.
curl -i "$BASE/register" -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{"login":"newarmy","password":"Strong!123"}'
# Повтор того же запроса: 409.
curl -i "$BASE/register" -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{"login":"weakarmy","password":"weak"}' # 422

# -c сохраняет cookie в файл, -b отправляет сохранённую cookie.
# Файлы cookie временные и не должны попадать в Git.
COOKIE_DIR=$(mktemp -d)
trap 'rm -rf "$COOKIE_DIR"' EXIT
curl -i -c "$COOKIE_DIR/user" "$BASE/login" -H "Origin: $ORIGIN" \
  -H 'Content-Type: application/json' -d '{"login":"newarmy","password":"Strong!123"}'
curl -b "$COOKIE_DIR/user" "$BASE/me"
TOPIC=$(curl -fsS -b "$COOKIE_DIR/user" "$BASE/topics" -H "Origin: $ORIGIN" \
  -H 'Content-Type: application/json' -d '{"title":"Любимый трек","category":"music","body":"Давайте обсудим"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
MSG=$(curl -fsS -b "$COOKIE_DIR/user" "$BASE/topics/$TOPIC/messages" -H "Origin: $ORIGIN" \
  -H 'Content-Type: application/json' -d '{"body":"Мне нравится Spring Day"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -i -X DELETE -b "$COOKIE_DIR/user" -H "Origin: $ORIGIN" "$BASE/topics/$TOPIC" # 403
curl -i -b "$COOKIE_DIR/user" "$BASE/users" # 403

# Демонстрационные аккаунты: пароль берём из .env.
DEMO=$(sed -n 's/^DEMO_PASSWORD=//p' .env)
for ROLE in moderator admin; do
  curl -fsS -c "$COOKIE_DIR/$ROLE" "$BASE/login" -H "Origin: $ORIGIN" \
    -H 'Content-Type: application/json' \
    -d "$(python3 -c 'import json,sys; print(json.dumps({"login":sys.argv[1],"password":sys.argv[2]}))' "$ROLE" "$DEMO")"
done
curl -i -X DELETE -b "$COOKIE_DIR/moderator" -H "Origin: $ORIGIN" "$BASE/messages/$MSG" # 200
curl -b "$COOKIE_DIR/admin" "$BASE/users"
USER_ID=$(curl -fsS -b "$COOKIE_DIR/user" "$BASE/me" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -i -X PUT -b "$COOKIE_DIR/admin" "$BASE/users/$USER_ID/role" -H "Origin: $ORIGIN" \
  -H 'Content-Type: application/json' -d '{"role":"moderator"}' # 200
curl -i -X DELETE -b "$COOKIE_DIR/admin" -H "Origin: $ORIGIN" "$BASE/topics/$TOPIC" # 200
curl -b "$COOKIE_DIR/admin" "$BASE/audit"
curl -b "$COOKIE_DIR/admin" "$BASE/stats"
# CSRF: даже с cookie администратора чужой Origin запрещён.
curl -i -X POST -b "$COOKIE_DIR/admin" -H 'Origin: https://other.example' "$BASE/logout" # 403
curl -i -X POST -b "$COOKIE_DIR/user" -c "$COOKIE_DIR/user" -H "Origin: $ORIGIN" "$BASE/logout"
curl -i -b "$COOKIE_DIR/user" "$BASE/me" # 401
unset DEMO
rm -rf "$COOKIE_DIR"
trap - EXIT
```

При изменении порта используйте соответствующий `BASE` и `ORIGIN`.

## Безопасность: что сделано

- Argon2id со случайной солью для каждого пароля. Параметры `ARGON2_TIME_COST`, `ARGON2_MEMORY_COST`, `ARGON2_PARALLELISM` и `HASH_SCHEME` находятся в окружении. В БД только строка хэша.
- Логин строго 3–32 символа из `[A-Za-z0-9._-]`. Пароль 8–256 символов, заглавная и строчная буквы, цифра и специальный символ. Верхняя граница — дополнительное защитное ограничение. Логин регистрозависимый.
- Уникальный индекс логина и обработка `IntegrityError` защищают от дубликатов, в том числе при конкурентной регистрации.
- Поля запроса сверх схемы запрещены. Самоназначение роли при регистрации невозможно.
- Вместо JWT применяется `SessionMiddleware` (Starlette): браузер получает подписанную cookie `bora_session` с ID пользователя. Подпись защищает от подмены, но не шифрует содержимое. Пароль и роль в cookie не хранятся. `HttpOnly`, `SameSite=Strict`, срок `SESSION_MINUTES` (60 по умолчанию); в production включается `Secure`. Сервер проверяет реальные права из БД при каждом защищённом запросе. Выход очищает cookie браузера; скопированная действующая cookie без серверного хранилища не отзывается немедленно.
- Защита от CSRF: для всех изменяющих запросов проверяется `Origin` (точное совпадение, отсутствие заголовка тоже запрещено). По умолчанию разрешены `http://localhost:FRONTEND_PORT` и `http://127.0.0.1:FRONTEND_PORT`. Для другого адреса или Vite dev-сервера задайте `APP_ORIGIN` (например `http://localhost:5173`); для production — точный HTTPS-origin. GET не изменяет данные. `HttpOnly` защищает от чтения cookie скриптами, а не от CSRF.
- Пароли не выдаются в API, не выводятся в логи. Ошибки валидации не возвращают исходный `input`. SQLAlchemy скрывает параметры запросов, access log отключён для API, структурированные события содержат только безопасные поля.
- Текст сообщений рендерится React как текст, без вставки HTML. Nginx добавляет защитные HTTP-заголовки.
- `.env` с локальными значениями исключён из Git. `.env.example` содержит только шаблоны. `init_env.py` генерирует случайные локальные значения. Демо-режим запрещён при APP_ENV=production.
- Это локальный учебный проект; публичное развёртывание требует HTTPS, ограничения частоты запросов, полноценной политики сессий и безопасного отдельного создания администратора. Не выставлять демонстрационные аккаунты в интернет.

## Логи и тесты

Логи JSON содержат timestamp, level, event и безопасные поля. События `registration_success` и `registration_duplicate` — INFO, `validation_failed` и `internal_error` — ERROR. Просмотр: `docker compose logs backend`.

Запуск pytest на изолированной временной SQLite (не меняет основную PostgreSQL):

```bash
docker compose exec backend pytest -q
```

Для проверки именно PostgreSQL создать отдельную тестовую базу (тесты применяют и откатывают миграции, поэтому **не указывать рабочую БД**):

```bash
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" bora_test'
docker compose exec backend sh -c 'TEST_DATABASE_URL="${DATABASE_URL%/*}/bora_test" pytest -q'
```

11 тестов: три сценария регистрации (успешная, повторный логин, невалидные данные), вход/выход/CSRF, разрешённые и запрещённые действия пользователя, модерация, назначение ролей, управление форумом, безопасные логи, перенос старой базы на одну роль. Тест миграции всегда использует временную SQLite; остальные десять могут выполняться на отдельной PostgreSQL.

Результаты фактически выполненных проверок — `VERIFICATION.md`. Сценарии ручной проверки и необходимые скриншоты — `CHECKLIST.md`.

## Git и сдача

После распаковки можно создать репозиторий: `git init -b main`, `git add .`, `git status`, `git commit -m "Implement BORA forum with RBAC"`. Перед коммитом убедиться, что `.env` не входит в staged files (`git check-ignore .env`). Для командной работы каждому участнику фиксировать реальные изменения своей веткой и коммитами. Скриншот веток: `git log --all --graph --oneline --decorate`. Вклад участников укажите по фактической работе: backend, frontend, database, тесты, документация. Не вписывать вымышленные имена или коммиты.
