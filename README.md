# OSKOLKI APP v0.3 — visual redesign

**GitHub Pages:** [интерактивное превью](https://flawder31.github.io/oskolki-app/). Это демонстрационные данные в памяти вкладки; аккаунты и реальные чаты требуют отдельного API-сервера. Исходники рабочего FastAPI-приложения находятся в этом репозитории. Публикация Pages автоматически выполняется после изменений `main`, если проверки проходят. [Как быстро исправлять и публиковать](docs/GITHUB_PAGES.md).

## Новое: город и общение (v0.4)

Встроенная тёмная карта с показом точки выбранным друзьям, категория «Ищу тебя», карточки постов с реакциями, подбор знакомств с взаимными мэтчами и закреплённый общий чат «Осколки Live». Подписи районов пока выключены. Ссылка Telegram-группы подключена; сообщения с группой не синхронизируются. Подробности, запуск, миграция и фактические проверки: [docs/SOCIAL_v04.md](docs/SOCIAL_v04.md).

Текущие проверки: `.venv/Scripts/python -m pytest -q`, `node --check static/app.js`, `node --check static/social-ui.js`; браузер: `$env:PYTHONPATH='.'; .venv/Scripts/python tests/visual_smoke.py` (установленный Edge). Локальный нагрузочный прогон: `.venv/Scripts/python tests/load_social.py`.

Обновление UI от 06.12.2026: адаптивная верстка, предоставленный логотип и нижняя панель с центральной кнопкой создания сигнала. Результаты проверок и границы готовности: [docs/QA_v03_ui.md](docs/QA_v03_ui.md). Это локальная проверенная итерация, production-деплой и проверка на реальных клиентах Telegram ещё не выполнены.

# OSKOLKI APP — MVP 0.1.0 / CLOSED BETA

Рабочая стартовая реализация Telegram Mini App для одного города. Не боевой релиз: перед приглашением людей необходимы реальный Telegram smoke-test, юридические документы, ручная проверка безопасности и модерация. Полная спецификация: `docs/SPEC.md`. PDF предоставляется отдельно.

## Быстрый локальный запуск (без Telegram)

Python 3.12+; используется отдельная БД. Не вводите реальные персональные данные в демо. Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO="1"
$env:DB_PATH="data/demo.db"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Linux/macOS:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
DEMO=1 DB_PATH=data/demo.db python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Откройте http://127.0.0.1:8000. При входе выберите тестовый ID 1 (админ) или 2/3 (обычные пользователи), подтвердите 18+, создайте разные анкеты. В профиле админа откройте «Модерация», одобрите анкеты и объявления. Переключаться можно через «Выйти». Тестовые данные не встроены в БД, появляются только после ваших действий. QR в демо содержит localhost и не предназначен для сканирования другим телефоном.

## VPS и Telegram

1. Подберите VPS в РФ, проверьте требования к персональным данным; установите Docker Engine + Compose v2. DNS A/AAAA домена должен вести на VPS, открыты 80/443, SSH только с доверенных адресов; порт 8000 наружу не открывается.
2. Создайте бота в @BotFather через /newbot. Получите токен и username. Telegram ID админа получите через доверенный способ (например, временно отправьте /start своему боту и посмотрите только свой `message.from.id` через Bot API getUpdates, до запуска polling). Не раскрывайте токен и не публикуйте JSON update. Если токен утёк, отзовите его в BotFather.
3. Подготовьте реальную политику, правила и канал поддержки; заполните `POLICY_URL` (HTTPS), `SUPPORT_CONTACT`, `POLICY_VERSION`. Не используйте шаблон как готовый юридический документ.
4. Скопируйте `.env.example` в `.env`, заполните параметры. `DOMAIN` только домен без https://, `BOT_USERNAME` без @, `OWNER_IDS` — числовые Telegram ID через запятую. `APP_SHORT` оставьте пустым для Main Mini App. `DEMO=0` в production. Выполните:

```sh
chmod 600 .env
 docker compose config --quiet
 docker compose up -d --build
 docker compose ps
 curl -fsS https://YOUR_DOMAIN/health
```

Не публикуйте вывод `docker compose config` без `--quiet`: в нём могут быть секреты. Caddy получает сертификат автоматически при корректном DNS, доступных портах и успешной ACME-проверке.

5. В @BotFather: /mybots → ваш бот → Bot Settings → Configure Mini App → Enable Mini App. Укажите `https://YOUR_DOMAIN/` и включите Main Mini App. При желании настройте Menu Button (Web App URL). Для именованного приложения зарегистрируйте short name и используйте его в `APP_SHORT`. Названия меню могут меняться. Официальное руководство: https://core.telegram.org/bots/webapps.
6. Откройте `https://t.me/YOUR_BOT?startapp=home` (для именованного: `https://t.me/YOUR_BOT/YOUR_SHORT?startapp=home`). Проверьте два настоящих аккаунта на iOS и Android, при возможности Telegram Desktop. Проверьте `/start`, профиль, модерацию, QR, отклик, чат, бан, жалобы, удаление, повторный вход, реферальный параметр. Проверяйте демо только на отдельной БД. Если ранее на этом боте настроен webhook — отключите его осознанно перед запуском polling (не удаляйте чужую интеграцию). Не запускайте два poller одного бота.
7. До массового релиза пройдите launch gates из SPEC; первые тесты ограничьте добровольными совершеннолетними участниками. Не открывайте публикации без модератора.

## Обновление, резервирование

```sh
docker compose logs --tail=80 app
docker compose logs --tail=80 bot
docker compose exec -T app python -c "import sqlite3; a=sqlite3.connect('/data/oskolki.db'); b=sqlite3.connect('/data/backup.db'); a.backup(b); b.close(); a.close()"
docker compose cp app:/data/backup.db ./backup.db
```

Сохраните backup в зашифрованном защищённом хранилище в РФ; проверьте восстановление на отдельном экземпляре, затем удалите временные копии по регламенту. `docker compose down` сохраняет named volumes; `down -v` уничтожает БД. Не применяйте `down -v` к production. Перед обновлением сделайте backup; изменения schema.sql создают новые таблицы, но не являются системой миграций. Для следующей версии добавьте нумерованные миграции и процедуру rollback.

## Тесты

```sh
pip install pytest httpx
python -m pytest -q tests/test_app.py
node --check static/app.js
```

Необязательный UI smoke: `pip install playwright`, `playwright install chromium`, `python tests/browser_smoke.py`. В среде подготовки документации браузерная навигация была заблокирована политикой окружения; это не подтверждает работоспособность UI в Telegram. Тесты API и HMAC прошли, JS синтаксически проверен. Docker/ACME, живые Telegram SDK и Bot API не проверялись. Проверьте зависимости на CVE, проведите ручное и нагрузочное тестирование.

## Структура

- `app.py`: REST API, HMAC, сессии, модерация, контакты, XP; `schema.sql`: SQLite.
- `static/`: HTML, CSS, JS, SVG; `bot.py`: /start и /help, long polling.
- `Dockerfile`, `compose.yaml`, `Caddyfile`, `.env.example`: инфраструктура.
- `analytics.sql`: агрегаты, каналы, D7; `tests/`: тесты.
- `docs/SPEC.md`: концепция, дизайн, требования, безопасность, запуск и метрики.
- `docs/LEGAL_CHECKLIST.md`: черновик обязательных вопросов к оператору.
- `docs/*-concept.png`: исторические визуальные референсы, не скриншоты реализованного UI. В них могут быть старые названия, цифры и функции будущих версий.

## Поделиться

`?startapp=r_<code>` — приглашение; `i_<code>` — визитка; `p_<code>_<post_id>` — публикация; `c_<campaign>` — атрибуция кампании (латиница, цифры, `_`, до 32 символов). Подстановка параметра проверяется сервером через подписанный initData. Ссылки открывают Mini App, а не внешний сайт. За произвольный клик XP не начисляется. Приглашённый должен заполнить профиль, пройти проверку и вернуться минимум через 24 часа; `GET /api/me` квалифицирует реферал один раз.

## 0.2 — QA & visual update
For Windows use an installed Python 3.13 (`py -3.13 -m venv .venv`) if Python 3.12 is absent. Python 3.10 compatibility is not verified. See `docs/QA_0.2.md` for test results and limitations. To run server tests, install `pytest` and `httpx` in the virtual environment, then run `python -m pytest -q` from the project directory.
