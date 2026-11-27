from __future__ import annotations

from pathlib import Path

from mugitus.db.session import SessionFactory, get_session
from mugitus.db.store import (
    add_repository,
    list_repositories,
    remove_repository,
    reorder_repositories,
    update_counts,
)


def test_add_list_update_remove(db_factory: SessionFactory, tmp_path: Path) -> None:
    repo_path = tmp_path / "my-repo"
    repo_path.mkdir()

    with get_session(db_factory) as session:
        repo = add_repository(session, repo_path)
        assert repo.name == "my-repo"
        assert repo.sort_order == 0
        repo_id = repo.id

    with get_session(db_factory) as session:
        again = add_repository(session, repo_path)
        assert again.id == repo_id
        assert len(list_repositories(session)) == 1

    with get_session(db_factory) as session:
        updated = update_counts(session, repo_id, ahead=4, behind=1, changed=7)
        assert updated is not None
        assert updated.ahead_count == 4
        assert updated.behind_count == 1
        assert updated.changed_count == 7

    with get_session(db_factory) as session:
        assert remove_repository(session, repo_id) is True
        assert list_repositories(session) == []


def test_reorder_repositories(db_factory: SessionFactory, tmp_path: Path) -> None:
    first = tmp_path / "alpha"
    second = tmp_path / "beta"
    third = tmp_path / "gamma"
    first.mkdir()
    second.mkdir()
    third.mkdir()

    with get_session(db_factory) as session:
        a = add_repository(session, first)
        b = add_repository(session, second)
        c = add_repository(session, third)
        assert [repo.name for repo in list_repositories(session)] == ["alpha", "beta", "gamma"]
        ids = [a.id, b.id, c.id]

    with get_session(db_factory) as session:
        reorder_repositories(session, [ids[2], ids[0], ids[1]])

    with get_session(db_factory) as session:
        assert [repo.name for repo in list_repositories(session)] == ["gamma", "alpha", "beta"]
        assert [repo.sort_order for repo in list_repositories(session)] == [0, 1, 2]
