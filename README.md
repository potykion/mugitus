# Mugitus

Desktop-приложение на **Python + PySide6** для синхронизации нескольких git-репозиториев.

![Mugitus screenshot](assets/screenshot.png)

Сейчас: Hello World GUI, инфраструктура (`uv`, `ruff`, `mypy`, `pytest`) и сборка Windows `.exe` через GitHub Actions.

## Скачать latest

[mugitus.exe](https://github.com/potykion/mugitus/releases/latest/download/mugitus.exe)

После каждого пуша в `main` CI прогоняет QA и публикует свежий билд в [Releases → Latest](https://github.com/potykion/mugitus/releases/latest).

## Быстрый старт

Требования: Python ≥ 3.11, [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-groups
uv run mugitus
```

Или:

```bash
uv run python -m mugitus
```

Локально также: `run.bat`.
## QA

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

## Локальная сборка exe

```bash
uv sync --all-groups
uv run pyinstaller --noconfirm mugitus.spec
```

Готовый файл: `dist/mugitus.exe`.

## CI

Workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

1. Параллельно: `ruff`, `mypy`, `pytest`
2. После успеха на `main`: сборка Windows exe (PyInstaller) и публикация в release `latest`

## Структура

```
src/mugitus/     # приложение
tests/           # pytest
mugitus.spec     # PyInstaller
.github/workflows/ci.yml
AGENTS.md        # заметки для агентов
```

## Roadmap

Синхрон нескольких git-репозиториев (pull/push/status по набору remotes) — следующий этап.
