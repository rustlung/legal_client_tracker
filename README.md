# Legal Client Tracker

Мини-CRM для учёта обращений в юридической практике: список клиентов, статусы обработки, счётчики и уведомления о новых записях. Это демонстрационный проект, не заявление о коммерческой эксплуатации.

**Публичное демо:** https://crm.vsigaev.ru. Доступ защищён Basic Auth; логин и пароль предоставляются отдельно. Вводите только вымышленные данные: база общая для посетителей и периодически сбрасывается.

![Главная страница](docs/screenshots/main_page.png)
![Добавление клиента](docs/screenshots/adding_client.png)
![Настройки уведомлений](docs/screenshots/Notifications_settings.png)

## Сценарий и возможности

1. Откройте список восьми демонстрационных клиентов и статистику по статусам «Новый», «В работе», «Закрыт».
2. Добавьте вымышленного клиента и проверьте изменение общего счётчика.
3. Посмотрите сформированные Telegram- и email-уведомления. В демо они **не отправляются**.
4. Измените статус клиента в списке и проверьте соответствующий счётчик. На узком экране каждая запись показана карточкой.
5. В настройках переключите каналы, укажите демонстрационных получателей и выполните тестовую имитацию.

В обычном режиме включённые каналы отправляют сообщения через Telegram API Gateway и Resend. Ошибка доставки не отменяет сохранение клиента.

## Архитектура

Python 3.12, FastAPI, Jinja2, CSS и обычный JavaScript; SQLAlchemy 2.x с PostgreSQL 16; Pydantic для входных данных; HTTPX для интеграций; pytest для проверок. Docker Compose запускает `web` и `db`. База хранится в named volume и не публикует порт; FastAPI привязан к `127.0.0.1` на хосте.

```mermaid
flowchart LR
    Browser[Браузер] --> Proxy[Nginx и HTTPS на VPS]
    Proxy --> Web[FastAPI / Jinja2 / REST API]
    Web --> Services[Сервисы клиентов и уведомлений]
    Services --> DB[(PostgreSQL 16)]
    Services -->|обычный режим| Gateway[Telegram API Gateway]
    Services -->|обычный режим| Resend[Resend]
    Services -->|DEMO_MODE=true| Preview[Имитационные провайдеры]
```

Маршруты находятся в `app/routers`, логика в `app/services`, таблицы в `app/models`, валидация в `app/schemas`, страницы и ресурсы в `app/templates` и `app/static`. При запуске SQLAlchemy создаёт отсутствующие таблицы через `create_all()` и добавляет начальные записи. Миграций Alembic пока нет. Доступны `/health`, `/ready`, `/docs`, API клиентов, статистики и настроек уведомлений.

## Локальный запуск

Нужны Docker и Docker Compose. Создайте **новый** локальный файл `.env.local` по [.env.example](.env.example). Для обычного режима задайте `POSTGRES_PASSWORD`, оставьте `DEMO_MODE=false`, выберите свободный `WEB_PORT`. Ключи уведомлений необязательны.

Пример PowerShell для `WEB_PORT=8000`:

```powershell
docker compose --env-file .env.local -p legal-client-tracker-local config --quiet
docker compose --env-file .env.local -p legal-client-tracker-local up --build -d
docker compose --env-file .env.local -p legal-client-tracker-local ps
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
Start-Process http://127.0.0.1:8000/
docker compose --env-file .env.local -p legal-client-tracker-local down
```

Подставьте свой `WEB_PORT` вместо `8000`. `down` сохраняет named volume; **не используйте `down -v` для нужной базы**. Изменение `POSTGRES_DB`, `POSTGRES_USER` или пароля после создания volume не меняет уже созданные учётные записи.

### Конфигурация

| Переменная | Назначение |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | База и роль приложения; пароль обязателен для Compose. |
| `POSTGRES_BOOTSTRAP_USER`, `POSTGRES_BOOTSTRAP_PASSWORD` | Отдельная начальная роль и пароль **только для новой демо-базы**. |
| `WEB_PORT` | Локальный порт FastAPI на `127.0.0.1`; внутри контейнера `8000`. |
| `DEMO_MODE` | `false` по умолчанию; серверный переключатель демонстрационных ограничений. |
| `FORWARDED_ALLOW_IPS` | Адрес доверенного reverse proxy с точки зрения контейнера; по умолчанию `127.0.0.1`. |
| `TELEGRAM_GATEWAY_URL`, `TELEGRAM_GATEWAY_KEY` | Полный URL метода `sendMessage` и ключ Gateway; для демо ключ не нужен. |
| `TELEGRAM_CHAT_ID` | Начальный Chat ID только при первом создании настроек в обычном режиме. |
| `RESEND_API_KEY`, `NOTIFICATION_EMAIL_FROM` | Ключ Resend и отправитель; для демо не нужны. |
| `NOTIFICATION_EMAIL_TO` | Начальный получатель только при первом создании настроек в обычном режиме. |

`DATABASE_URL` предусмотрен для запуска Python вне Compose; Compose собирает подключение из `POSTGRES_*` и не передаёт `DATABASE_URL` в `web`. `.env*`, кроме `.env.example`, исключены из Git и контекста Docker-сборки. Не помещайте секреты в коммиты и URL.

### Уведомления в обычном режиме

Telegram использует только выделенный Gateway. `TELEGRAM_GATEWAY_URL` содержит **полный** URL `sendMessage`, `TELEGRAM_GATEWAY_KEY` передаётся сервером как Bearer-токен. Токен бота хранится на стороне Gateway; прямого обращения приложения к Telegram Bot API нет. Получатель задаётся как Chat ID на странице настроек. При выключенном канале сетевого запроса нет.

Для email задайте `RESEND_API_KEY` и `NOTIFICATION_EMAIL_FROM`, затем укажите адрес получателя в интерфейсе. `NOTIFICATION_EMAIL_TO` действует лишь при первом заполнении новой базы; далее адрес из базы имеет приоритет. Если отправитель использует `resend.dev`, интерфейс предупреждает об ограничениях тестового домена. Для отправки на произвольные адреса нужен подтверждённый домен отправителя; приложение не проверяет его статус через Resend.

### Демонстрационное окружение

Используйте **отдельный Compose project и новый named volume**. В новом `.env.demo.local` укажите `POSTGRES_DB=legal_client_tracker_demo`, `POSTGRES_USER=legal_client_tracker_demo`, `DEMO_MODE=true`, свободный `WEB_PORT`, два разных случайных пароля (`POSTGRES_PASSWORD` и `POSTGRES_BOOTSTRAP_PASSWORD`) и отдельное имя `POSTGRES_BOOTSTRAP_USER`, например `legal_client_tracker_bootstrap`. Оставьте ключи Telegram и Resend пустыми.

```powershell
docker compose --env-file .env.demo.local -p legal-client-tracker-demo config --quiet
docker compose --env-file .env.demo.local -p legal-client-tracker-demo up --build -d
docker compose --env-file .env.demo.local -p legal-client-tracker-demo ps
```

На новой демо-базе создаётся отдельная роль приложения без прав суперпользователя. Приложение дополнительно сверяет фактические имя базы и роль. Демо содержит восемь вымышленных клиентов, ограничение в 100 клиентов, предел размера изменяющего API-запроса 8192 байт и длины полей. Даже при случайной передаче рабочих ключей оба провайдера заменяются серверной имитацией. Получатели, тема и текст отображаются без реальной отправки. Посетители видят изменения друг друга до очередного сброса.

Сброс выполняется **только из CLI**, без HTTP endpoint:

```powershell
docker compose --env-file .env.demo.local -p legal-client-tracker-demo exec -T web python -m app.reset_demo --confirm-reset-demo
```

Команда проверяет `DEMO_MODE`, фактические имя базы `legal_client_tracker_demo`, роль `legal_client_tracker_demo` и аргумент подтверждения. Она транзакционно восстанавливает восемь клиентов и настройки; при ошибке изменения откатываются.

## Reverse proxy и HTTPS

На VPS Nginx принимает HTTPS и проксирует запросы к `127.0.0.1:<WEB_PORT>`. Uvicorn запущен с `--proxy-headers`; он учитывает `X-Forwarded-Proto` и `X-Forwarded-For` **только** от источника из `FORWARDED_ALLOW_IPS`. По умолчанию разрешён `127.0.0.1`, wildcard `*` не используется.

Для Nginx на хосте источником соединения внутри Docker обычно является шлюз сети Compose. После запуска сети определите его фактический адрес:

```bash
docker network inspect legal-client-tracker-demo_default --format '{{(index .IPAM.Config 0).Gateway}}'
```

Укажите полученный адрес в `FORWARDED_ALLOW_IPS` демо-конфигурации и пересоздайте только `web`. **Не копируйте адрес из чужой установки:** при пересоздании Docker-сети он может измениться. Доверяйте только адресу реального proxy peer. Nginx должен устанавливать собственные заголовки, например:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_pass http://127.0.0.1:18001;
```

Последняя строка — пример для `WEB_PORT=18001`. Basic Auth, ограничения частоты и соединений, TLS и размер запроса настраиваются в Nginx отдельно. После настройки проверьте HTTPS-ссылки на CSS и JavaScript в HTML и отсутствие внешнего доступа к локальному порту.

### Пример ежедневного сброса через systemd

Ниже пример для **условного** пути `/srv/legal-client-tracker`. Проверьте путь к `docker`, имя Compose-проекта, файл окружения и часовой пояс своего сервера. Настройка выполняется вручную и не входит в Compose.

```ini
# /etc/systemd/system/legal-client-tracker-demo-reset.service
[Unit]
Description=Restore Legal Client Tracker demo data
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=/srv/legal-client-tracker
ExecStart=/usr/bin/docker compose --env-file .env.demo.local -p legal-client-tracker-demo exec -T web python -m app.reset_demo --confirm-reset-demo
```

```ini
# /etc/systemd/system/legal-client-tracker-demo-reset.timer
[Unit]
Description=Daily Legal Client Tracker demo reset

[Timer]
OnCalendar=*-*-* 04:00:00 Europe/Samara
Persistent=true
Unit=legal-client-tracker-demo-reset.service

[Install]
WantedBy=timers.target
```

После установки проверьте календарь через `systemd-analyze calendar`, выполните service вручную, изучите `journalctl`, затем включите timer. Ежедневный сброс может прервать работу активного посетителя с созданной записью; об этом сообщает баннер приложения.

## Тесты

Обычные тесты работают с изолированной SQLite в памяти и не обращаются к внешним уведомлениям. Версии прямых и транзитивных зависимостей зафиксированы в `requirements*.txt` и `constraints.txt` по чистой сборке Python 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest -q
```

PostgreSQL-специфичные тесты вынесены в `tests/postgres_integration.py` и `tests/demo_postgres_integration.py` и не запускаются обычным `pytest`. Их запускают только с явными opt-in переменными в **одноразовых** Compose-проектах с выделенной базой и volume. Демонстрационный набор требует `LCT_RUN_DEMO_POSTGRES_TESTS=1`, базу и роль `legal_client_tracker_demo` и внутренний хост `db`; тесты сбрасывают данные. Не направляйте их на рабочий экземпляр.

## Известные ограничения

- Нет пользовательских учётных записей и ролей внутри CRM; публичный доступ ограничен Basic Auth на reverse proxy.
- Общая демонстрационная база сбрасывается по расписанию; параллельные посетители видят изменения друг друга.
- `create_all()` создаёт отсутствующие таблицы, но не заменяет миграции схемы для будущих изменений.
- Уведомления отправляются синхронно после сохранения клиента; очереди и истории доставок нет.
- В текущем интерфейсе нет удаления клиента или хранения файлов.
