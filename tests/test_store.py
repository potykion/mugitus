from __future__ import annotations

from pathlib import Path

from mugitus.db.session import SessionFactory, get_session
from mugitus.db.store import add_repository, list_repositories, remove_repository, update_counts


def test_add_list_update_remove(db_factory: SessionFactory, tmp_path: Path) -> None:
    repo_path = tmp_path / "my-repo"
    repo_path.mkdir()

    with get_session(db_factory) as session:
        repo = add_repository(session, repo_path)
        assert repo.name == "my-repo"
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
