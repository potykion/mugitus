# Mugitus

Desktop-приложение на **Python + PySide6** для синхронизации нескольких git-репозиториев.

![Mugitus screenshot](assets/screenshot.png)

Сейчас: Hello World GUI, инфраструктура (`uv`, `ruff`, `mypy`, `pytest`) и сборка Windows `.exe` через GitHub Actions.

## Скачать latest

[mugitus.exe](https://github.com/potykion/mugitus/releases/latest/download/mugitus.exe)

После каждого пуша в `main` CI прогоняет QA и публикует свежий билд в [Releases](https://github.com/potykion/mugitus/releases/latest) с версионным тегом `vMAJOR.MINOR.PATCH`, где PATCH — число коммитов в `main`. Та же версия видна в заголовке окна, подписи и статус-баре приложения, а также в свойствах exe (Windows VERSIONINFO).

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
2. После успеха на `main`: сборка Windows exe (версия `MAJOR.MINOR.PATCH` вшивается скриптом `scripts/stamp_version.py`) и публикация versioned-релиза `vX.Y.Z` (`Mugitus vX.Y.Z`, asset `mugitus.exe`); ссылка `releases/latest/download/mugitus.exe` при этом всегда указывает на актуальную версию

Версия задаётся так: major.minor берётся из `[project] version` в `pyproject.toml` (руками бампится только он, напр. `0.2.0`), patch = число коммитов в `HEAD`. Локально из исходников приложение показывает базовую версию из `src/mugitus/_version.py`.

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
