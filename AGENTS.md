# AGENTS.md — Mugitus

Краткая карта проекта для AI/агентов. Цель продукта: desktop-приложение для синхронизации нескольких git-репозиториев.

## Стек

| Слой | Выбор |
|------|--------|
| Язык | Python ≥ 3.11 |
| GUI | PySide6 |
| Пакетный менеджер | uv |
| ORM / миграции | SQLAlchemy 2 + Alembic |
| БД | SQLite (`%APPDATA%/mugitus/mugitus.db` на Windows) |
| Линтер/формат | ruff |
| Типы | mypy (strict) |
| Тесты | pytest + pytest-qt |
| Сборка | PyInstaller (`mugitus.spec`) |
| CI | GitHub Actions |

## Layout

- `src/mugitus/` — пакет приложения
  - `app.py` — `MainWindow`, `create_app`, `run`
  - `autostart.py` — опция Launch at Windows startup (HKCU Run)
  - `theme.py` — светлая/тёмная палитры, QSS, QPalette, персист выбора в `QSettings("Mugitus", "Mugitus")` (`ui/theme`)
  - `dwm.py` — тонировка нативного caption/border окна под тему (Windows 11+)
  - `single_instance.py` — один экземпляр приложения: эксклюзивность через `QSharedMemory` (`QtCore`), активация окна первого инстанса через `QLocalServer`/`QLocalSocket` (`PySide6.QtNetwork`, не `QtCore`); второй запуск активирует окно первого и выходит
  - `paths.py` — каталог данных и URL SQLite
  - `db/` — модели, session, store, migrate
  - `alembic/` — миграции (upgrade на старте)
  - `gitops/` — обёртка над системным `git` (status/fetch/push/pull)
  - `widgets/` — UI-виджеты строк репозитория
  - `icons.py` — рендер SVG-иконок (`resources/icons/*.svg`) в тонированные `QIcon` через `PySide6.QtSvg`
  - `workers.py` — фоновые QRunnable для git-операций
  - `__init__.py` — `main()`, `__version__`
  - `__main__.py` — `python -m mugitus`
- `tests/` — unit/UI-тесты (offscreen Qt в CI)
- `mugitus.spec` — one-file Windows exe, без консоли
- `.github/workflows/ci.yml` — QA + build параллельно → release `latest`

## Команды

```bash
uv sync --all-groups
uv run mugitus
uv run ruff check .
uv run ruff format .
uv run mypy
uv run pytest
uv run pyinstaller --noconfirm mugitus.spec
```

Lockfile: `uv.lock` — всегда коммитить. Зависимости только через `uv add` / `uv add --dev`.

## CI / релизы

- На PR и push: jobs `ruff`, `mypy`, `pytest` параллельно
- На push в `main`: `build-exe` параллельно с QA → artifact; `release` только после успеха QA + build
- Публичная ссылка: `https://github.com/potykion/mugitus/releases/latest/download/mugitus.exe`
- Версионирование билдов: версия = `MAJOR.MINOR.PATCH`, где major.minor — из `[project] version` в `pyproject.toml` (бампится вручную), patch = число коммитов в `HEAD`. CI-job `build-exe` перед PyInstaller запускает `scripts/stamp_version.py` (прошивает `src/mugitus/_version.py` + отдаёт version в `GITHUB_OUTPUT`), релиз публикуется с тегом `vX.Y.Z` и тайтлом `Mugitus vX.Y.Z`, asset — `mugitus.exe` (поэтому `latest/download/mugitus.exe` всегда актуальна). Версия видна в заголовке окна, подписи, статус-баре (label `versionLabel`), Settings → About и в Windows VERSIONINFO exe (`mugitus.spec` генерирует `version_info` из `_version.py`). Не коммитить застампленный `_version.py` с CI-патчем

Не ломай gate: release не должен публиковать `latest`, если QA упал.

## Конвенции

- Код и публичные строки UI пока на английском; комментарии/docs агентам — можно на русском
- Strict mypy; для `PySide6.*` и `alembic.*` разрешён `ignore_missing_imports`
- Перед коммитом/пушем и в конце чат-сессии с правками кода — всегда прогонять QA локально: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` (для win32-only кода ещё `uv run mypy --platform linux`), `uv run pytest`. Не пушить, пока локальный QA красный
- Не коммить `.venv/`, `dist/`, `build/`, `__pycache__/`
- Не пушь `--force` в `main`
- Коммиты — только по явной просьбе пользователя (если агент работает в Cursor)
- Секреты не хранить: опираться на системный git credential helper

## Текущий функционал

1. Добавление git-репо через системный проводник (`QFileDialog`)
2. Список репозиториев из SQLite
3. Push / Pull с отображением числа коммитов ahead/behind
4. Кнопка Check for Updates — `git fetch` + пересчёт счётчиков для всех репо (также автоматически на старте)
5. Фоновый poll локальных uncommitted + ahead (для push) каждые 30 с и при фокусе окна (`fetch=False`, без busy UI)
6. Drag-and-drop реордер репозиториев (поле `sort_order`, ручка ⠿)
7. Settings → Launch at Windows startup (HKCU `...\Run`, только Windows; exe копируется в `%APPDATA%/mugitus/mugitus.exe`, чтобы не ломаться от `mugitus (1).exe` на Desktop)
8. Кнопка Update All — `pull --ff-only` для всех репо с `behind > 0` (пропускает busy и up-to-date; ждёт завершения remote check)
9. В строке репо на одной линии с названием — кнопки-иконки: папка (открыть в проводнике, полный путь в тултипе), GitHub, Bitbucket и «внешняя ссылка» (любой другой хост); тип хоста считает `remote_host_kind()` в `gitops/service.py`, SVG-ассеты (`resources/icons/*.svg`) рендерит в тонированный `QIcon` модуль `icons.py` (нужен `PySide6.QtSvg`)
10. Settings → Theme → Light / Dark / System (по умолчанию Dark); выбор сохраняется в QSettings; иконки ссылок, спиннеры и DWM caption перекрашиваются на лету
11. Кнопка-иконка терминала в строке репо (`terminalButton_{id}`) — открывает терминал в каталоге репо (`mugitus/terminal.py`: Windows Terminal → PowerShell → cmd, macOS Terminal, Linux-эмуляторы по списку)
