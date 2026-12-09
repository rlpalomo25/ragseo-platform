"""Website editing and deletion of doctrine documents (§8 menu rebuild)."""

import pytest
from app.config import get_settings
from app.models.chunk import DocChunk
from app.models.document import Document
from app.models.user import User
from app.services.auth_service import hash_password
from app.services.doc_ingestion import reconcile_doctrine

from tests.conftest import login


@pytest.fixture()
def doctrine_dirs(tmp_path, monkeypatch):
    settings = get_settings()
    baked = tmp_path / "baked"
    uploads = tmp_path / "uploads_doctrine"
    baked.mkdir()
    monkeypatch.setattr(settings, "doctrine_path", str(baked))
    monkeypatch.setattr(settings, "doctrine_upload_path", str(uploads))
    return baked, uploads


def test_update_overwrites_content_and_rechunks(client, db_session, test_user, doctrine_corpus):
    login(client, "testwriter", "secret123")
    doc = db_session.query(Document).filter(Document.doc_number == "100").one()

    response = client.put(
        f"/api/docs/{doc.id}",
        json={"content": "# Rewritten Doctrine\n\nNew governing guidance from the editor.\n"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["content"].startswith("# Rewritten Doctrine")
    assert body["content_overridden"] is True
    assert body["word_count"] >= 6

    db_session.refresh(doc)
    assert doc.content.startswith("# Rewritten Doctrine")
    assert doc.content_overridden is True
    chunks = db_session.query(DocChunk).filter(DocChunk.document_id == doc.id).all()
    assert chunks
    assert all("Rewritten Doctrine" in c.content for c in chunks)


def test_edited_document_survives_hourly_reconcile(db_session, doctrine_dirs):
    baked, _uploads = doctrine_dirs
    (baked / "Doc 500_ Library Doc.md").write_text(
        "# Original\n\nThe old on-disk body.\n", encoding="utf-8"
    )
    assert reconcile_doctrine(db_session)["created"] == 1
    doc = db_session.query(Document).filter(Document.doc_number == "500").one()

    # Simulate the website editor: DB content changes, the read-only file does not.
    doc.content = "# Edited in website\n\nThe new body stays in the DB.\n"
    doc.file_hash = "stale-hash-on-purpose"
    doc.content_overridden = True
    db_session.commit()

    stats = reconcile_doctrine(db_session)
    db_session.refresh(doc)
    assert stats["updated"] == 0
    assert doc.status == "active"
    assert doc.content.startswith("# Edited in website")


def test_delete_hides_document_from_active_list(client, db_session, test_user, doctrine_corpus):
    login(client, "testwriter", "secret123")
    doc = db_session.query(Document).filter(Document.doc_number == "100").one()

    response = client.delete(f"/api/docs/{doc.id}")
    assert response.status_code == 200
    assert response.json()["status"] == "deleted"

    listed = client.get("/api/docs").json()
    assert all(item["id"] != str(doc.id) for item in listed["documents"])


def test_viewer_cannot_edit_or_delete(client, db_session, doctrine_corpus):
    viewer = User(username="viewer", password_hash=hash_password("viewerpass"), role="viewer")
    db_session.add(viewer)
    db_session.commit()
    login(client, "viewer", "viewerpass")
    doc = db_session.query(Document).filter(Document.doc_number == "100").one()

    assert client.put(f"/api/docs/{doc.id}", json={"content": "# Nope"}).status_code == 403
    assert client.delete(f"/api/docs/{doc.id}").status_code == 403
