"""Repository CRUD helpers."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mugitus.db.models import Repository


def list_repositories(session: Session) -> list[Repository]:
    stmt = select(Repository).order_by(Repository.sort_order, Repository.id)
    return list(session.scalars(stmt).all())


def get_repository(session: Session, repo_id: int) -> Repository | None:
    return session.get(Repository, repo_id)


def add_repository(session: Session, path: Path) -> Repository:
    resolved = path.resolve()
    existing = session.scalar(select(Repository).where(Repository.path == str(resolved)))
    if existing is not None:
        return existing

    max_order = session.scalar(select(func.coalesce(func.max(Repository.sort_order), -1)))
    assert max_order is not None
    repo = Repository(path=str(resolved), name=resolved.name, sort_order=max_order + 1)
    session.add(repo)
    session.flush()
    return repo


def remove_repository(session: Session, repo_id: int) -> bool:
    repo = session.get(Repository, repo_id)
    if repo is None:
        return False
    session.delete(repo)
    return True


def reorder_repositories(session: Session, ordered_ids: Sequence[int]) -> None:
    repos = {repo.id: repo for repo in session.scalars(select(Repository)).all()}
    for index, repo_id in enumerate(ordered_ids):
        repo = repos.get(repo_id)
        if repo is not None:
            repo.sort_order = index
    session.flush()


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
