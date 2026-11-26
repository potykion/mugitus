# AGENTS.md — Mugitus

Краткая карта проекта для AI/агентов. Цель продукта: desktop-приложение для синхронизации нескольких git-репозиториев.

## Стек

| Слой | Выбор |
|------|--------|
| Язык | Python ≥ 3.11 |
| GUI | PySide6 |
| Пакетный менеджер | uv |
| Линтер/формат | ruff |
| Типы | mypy (strict) |
| Тесты | pytest + pytest-qt |
| Сборка | PyInstaller (`mugitus.spec`) |
| CI | GitHub Actions |

## Layout

- `src/mugitus/` — пакет приложения
  - `app.py` — `MainWindow`, `create_app`, `run`
  - `__init__.py` — `main()`, `__version__`
  - `__main__.py` — `python -m mugitus`
- `tests/` — unit/UI-тесты (offscreen Qt в CI)
- `mugitus.spec` — one-file Windows exe, без консоли
- `.github/workflows/ci.yml` — QA параллельно → build → release `latest`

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
- На push в `main` после QA: Windows exe → artifact + GitHub Release tag `latest`
- Публичная ссылка: `https://github.com/potykion/mugitus/releases/latest/download/mugitus.exe`

Не ломай gate: build не должен стартовать, если QA упал.

## Конвенции

- Код и публичные строки UI пока на английском; комментарии/docs агентам — можно на русском
- Strict mypy; для `PySide6.*` разрешён `ignore_missing_imports`
- Не коммить `.venv/`, `dist/`, `build/`, `__pycache__/`
- Не пушь `--force` в `main`
- Коммиты — только по явной просьбе пользователя (если агент работает в Cursor)

## Следующая фича (контекст)

Синхрон нескольких git-репо:

1. Модель набора репозиториев (пути, remotes, ветки)
2. Операции: status / fetch / pull / push / sync
3. UI: список репо + статус + действия
4. Безопасность: никакого хранения секретов в репо; опираться на системный git credential helper

Пока в коде только Hello World — не выдумывай доменную логику sync без запроса.
