"""Upload validation tests (IS-02)."""

import io
import uuid
import zipfile

import pytest

from backend.app.api.routes import upload as upload_mod


def _make_docx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", "<document><body/></document>")
    return buf.getvalue()


@pytest.fixture()
def session_id(tmp_path, monkeypatch):
    sid = str(uuid.uuid4())
    (tmp_path / sid / "resumes").mkdir(parents=True)
    monkeypatch.setattr(upload_mod, "_storage_dir", lambda: tmp_path)
    return sid


def test_upload_valid_pdf_omits_saved_path(client, session_id):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("my resume.pdf", b"%PDF-1.4\n%fake-content\n", "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body == {"filename": "my_resume.pdf", "session_id": session_id}
    assert "saved_path" not in body


def test_upload_valid_docx(client, session_id):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={
            "file": (
                "cv.docx",
                _make_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert res.status_code == 200
    assert res.json()["filename"] == "cv.docx"
    assert "saved_path" not in res.json()


def test_upload_rejects_empty_pdf_and_docx(client, session_id):
    for name, ctype in [("empty.pdf", "application/pdf"), ("empty.docx", "application/zip")]:
        res = client.post(
            "/api/upload/resume",
            data={"session_id": session_id},
            files={"file": (name, b"", ctype)},
        )
        assert res.status_code == 400
        assert "empty" in res.json()["detail"].lower()


def test_upload_rejects_corrupt_pdf(client, session_id):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("bad.pdf", b"not a real pdf at all", "application/pdf")},
    )
    assert res.status_code == 400
    assert "%PDF-" in res.json()["detail"]


def test_upload_rejects_corrupt_docx_and_doc(client, session_id):
    res_docx = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("bad.docx", b"PK\x03\x04truncated-junk", "application/zip")},
    )
    assert res_docx.status_code == 400

    res_doc = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("bad.doc", b"plain text pretending to be doc", "application/msword")},
    )
    assert res_doc.status_code == 400


def test_upload_rejects_mismatched_content_type(client, session_id):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("resume.pdf", b"%PDF-1.4\n", "text/plain")},
    )
    assert res.status_code == 415
    assert "content type" in res.json()["detail"].lower()


def test_upload_rejects_unsupported_extension(client, session_id):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 415


def test_upload_rejects_oversize_file(client, session_id, monkeypatch):
    monkeypatch.setattr(upload_mod, "MAX_RESUME_SIZE_BYTES", 32)
    res = client.post(
        "/api/upload/resume",
        data={"session_id": session_id},
        files={"file": ("big.pdf", b"%PDF-1.4\n" + b"A" * 64, "application/pdf")},
    )
    assert res.status_code == 413


def test_upload_sanitizes_posix_and_windows_path_traversal(client, session_id, tmp_path):
    for bad_name in ["../../evil.pdf", r"..\..\evil.pdf", "../dir/my..cv$.pdf"]:
        res = client.post(
            "/api/upload/resume",
            data={"session_id": session_id},
            files={"file": (bad_name, b"%PDF-1.4\nok", "application/pdf")},
        )
        assert res.status_code == 200
        fname = res.json()["filename"]
        assert "/" not in fname and "\\" not in fname and ".." not in fname
        saved = tmp_path / session_id / "resumes" / fname
        assert saved.exists()
        assert saved.resolve().parent == (tmp_path / session_id / "resumes").resolve()


def test_upload_rejects_path_traversal_session_id(client):
    res = client.post(
        "/api/upload/resume",
        data={"session_id": "../other"},
        files={"file": ("cv.pdf", b"%PDF-1.4\nok", "application/pdf")},
    )
    assert res.status_code == 400
