"""Repository CRUD helpers."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mugitus.db.models import Repository


def list_repositories(session: Session) -> list[Repository]:
    stmt = select(Repository).order_by(Repository.name, Repository.id)
    return list(session.scalars(stmt).all())


def get_repository(session: Session, repo_id: int) -> Repository | None:
    return session.get(Repository, repo_id)


def add_repository(session: Session, path: Path) -> Repository:
    resolved = path.resolve()
    existing = session.scalar(select(Repository).where(Repository.path == str(resolved)))
    if existing is not None:
        return existing

    repo = Repository(path=str(resolved), name=resolved.name)
    session.add(repo)
    session.flush()
    return repo


def remove_repository(session: Session, repo_id: int) -> bool:
    repo = session.get(Repository, repo_id)
    if repo is None:
        return False
    session.delete(repo)
    return True


def update_counts(
    session: Session,
    repo_id: int,
    *,
    ahead: int,
    behind: int,
    changed: int,
) -> Repository | None:
    repo = session.get(Repository, repo_id)
    if repo is None:
        return None
    repo.ahead_count = ahead
    repo.behind_count = behind
    repo.changed_count = changed
    session.flush()
    return repo
