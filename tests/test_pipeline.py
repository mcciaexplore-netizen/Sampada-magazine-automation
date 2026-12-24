from pathlib import Path

from main import clean_text, detect_language, keywords_for, parse_contents, slugify, split_narration


def test_parse_contents_wrapped_title():
    text = "New Fuel-Cell Catalyst Could\nHelp Power Data Centers....................................55"
    assert parse_contents(text) == [("New Fuel-Cell Catalyst Could Help Power Data Centers", 55)]


def test_language_detection():
    assert detect_language("Food safety systems and reliable packaging") == "en"
    assert detect_language("यश ट्रेडिंग कंपनीकडून फळे आणि भाज्यांची निर्यात केली जाते") == "mr"


def test_slug_non_latin_is_stable():
    assert slugify("मराठी शीर्षक") == slugify("मराठी शीर्षक")


def test_clean_hyphenated_line_break():
    assert clean_text("inter-\nnational") == "international"


def test_keywords_have_signal():
    words = keywords_for("Packaging safety traceability packaging automation", "Food Safety")
    assert "packaging" in words and "traceability" in words


def test_long_narration_is_chunked_without_loss():
    text = "First paragraph.\n\n" + ("second sentence " * 40)
    chunks = split_narration(text, limit=100)
    assert len(chunks) > 2
    assert "First paragraph." in chunks[0]


def test_qr_placeholder_text_is_stripped():
    from main import strip_qr_noise
    text = "Final sentence. Scan the QR code to listen to the gist of the article."
    assert "scan" not in strip_qr_noise(text).lower()
    assert strip_qr_noise(text).startswith("Final sentence.")


def test_articles_selected_only_when_qr_inside_range():
    import tempfile
    from pathlib import Path
    import pandas as pd
    from magazine_app import select_articles_containing_qr
    manifest = Path(tempfile.mkdtemp()) / "manifest.csv"
    pd.DataFrame([
        {"id": "p005", "pdf_start_page": 3, "pdf_end_page": 5, "selected": "yes"},
        {"id": "p008", "pdf_start_page": 6, "pdf_end_page": 12, "selected": "yes"},
    ]).to_csv(manifest, index=False)
    frame = select_articles_containing_qr(manifest, [12])
    assert list(frame["selected"]) == ["no", "yes"]
    assert set(select_articles_containing_qr(manifest, [])["selected"]) == {"no"}


def test_issue_overrides_are_per_issue():
    from main import issue_overrides
    config = {"issue_overrides": {"2026-08": {"article_titles": {"5": "X"}}}}
    assert issue_overrides(config, "2026-08")["article_titles"]["5"] == "X"
    assert issue_overrides(config, "2026-09") == {}


def test_restart_automation_clears_finalize_lock(monkeypatch):
    import job_state

    monkeypatch.setattr(job_state, "USE_REDIS", False)
    job_state._local_store.clear()
    job_state.start_job("2026-12", 2)
    assert job_state.try_acquire_finalize_lock("2026-12") is True
    assert job_state.try_acquire_finalize_lock("2026-12") is False

    job_state.start_job("2026-12", 3)
    assert job_state.try_acquire_finalize_lock("2026-12") is True


def test_issue_key_validation():
    from fastapi import HTTPException
    from backend_api import validate_issue_key

    validate_issue_key("2026-12")
    for invalid in ("2026-13", "2026", "../2026-12", ""):
        try:
            validate_issue_key(invalid)
        except HTTPException as error:
            assert error.status_code == 400
        else:
            raise AssertionError(f"invalid issue key accepted: {invalid}")


def test_full_issue_metadata_and_narration_use_the_same_media_slug(tmp_path, monkeypatch):
    import csv
    import main

    work_dir = tmp_path / "2027-01-k60bcjqc"
    article = work_dir / "articles" / "full.txt"
    article.parent.mkdir(parents=True)
    article.write_text(
        "This magazine issue brings together useful business insights and practical advice. "
        "Readers can explore new opportunities, learn from industry experts, and apply these "
        "ideas to strengthen their organizations.",
        encoding="utf-8",
    )
    manifest = work_dir / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "selected", "title", "article_file", "language"])
        writer.writeheader()
        writer.writerow({
            "id": "full",
            "selected": "yes",
            "title": "January Full Magazine",
            "article_file": "articles/full.txt",
            "language": "en",
        })

    metadata_path = main.metadata_and_script(
        manifest,
        work_dir,
        {"magazine_name": "Sampada", "publisher": "MCCIA"},
    )
    with metadata_path.open("r", encoding="utf-8-sig", newline="") as stream:
        metadata = next(csv.DictReader(stream))
    assert (work_dir / metadata["script_file"]).is_file()

    async def fake_synthesize_chunks(chunks, voice, rate, output_paths):
        for path in output_paths:
            path.write_bytes(b"audio")
        return []

    monkeypatch.setattr(main, "synthesize_chunks", fake_synthesize_chunks)
    audio = main._narrate_row(
        {"id": "full", "title": "January Full Magazine", "language": "en"},
        work_dir,
        {"performance": {"reuse_completed_files": False}, "voices": {"en": "en-IN-NeerjaNeural"}},
        work_dir / "audio",
    )
    assert audio.name == metadata["audio_file"]


def test_audio_api_processes_one_requested_article_and_persists_its_outputs(monkeypatch, tmp_path):
    import backend_api
    from fastapi import HTTPException

    rows = [
        {"id": "p001", "title": "First article", "language": "en"},
        {"id": "p002", "title": "Second article", "language": "en"},
    ]
    processed = []
    uploaded = []
    monkeypatch.setattr(
        backend_api,
        "issue_context",
        lambda issue_key: (tmp_path, tmp_path / "manifest.csv", {}),
    )
    monkeypatch.setattr(backend_api, "iter_manifest", lambda manifest: rows)
    monkeypatch.setattr(backend_api, "load_config", lambda path: {})

    def narrate(row, work_dir, config, audio_dir):
        processed.append(row["id"])
        audio_dir.mkdir(parents=True, exist_ok=True)
        captions_dir = work_dir / "captions"
        captions_dir.mkdir(exist_ok=True)
        audio_path = audio_dir / f'{row["id"]}.mp3'
        audio_path.write_bytes(b"audio")
        (captions_dir / f'{row["id"]}.srt').write_text("captions", encoding="utf-8")
        return audio_path

    monkeypatch.setattr(backend_api, "_narrate_row", narrate)
    monkeypatch.setattr(
        backend_api.blob_store,
        "put_file",
        lambda local_path, pathname: uploaded.append(pathname),
    )
    monkeypatch.setattr(backend_api, "status_summary", lambda work_dir: {"audio": 1, "selected": 2})

    result = backend_api.audio(backend_api.MediaPayload(issue_key="2027-01", article_id="p002"))

    assert processed == ["p002"]
    assert uploaded == [
        "issues/2027-01/audio/p002.mp3",
        "issues/2027-01/captions/p002.srt",
    ]
    assert result["items"] == [{"article_id": "p002", "reused": False}]
    assert result["stats"] == {"audio": 1, "selected": 2}

    try:
        backend_api.audio(backend_api.MediaPayload(issue_key="2027-01", article_id="unknown"))
    except HTTPException as error:
        assert error.status_code == 404
    else:
        raise AssertionError("audio accepted an article that was not selected")


def test_video_api_processes_one_requested_article_and_persists_its_outputs(monkeypatch, tmp_path):
    import backend_api

    rows = [
        {"id": "p001", "title": "First article", "language": "en"},
        {"id": "p002", "title": "Second article", "language": "en"},
    ]
    processed = []
    uploaded = []
    cards = tmp_path / "cards"
    videos = tmp_path / "videos"
    monkeypatch.setattr(
        backend_api,
        "issue_context",
        lambda issue_key: (tmp_path, tmp_path / "manifest.csv", {}),
    )
    monkeypatch.setattr(backend_api, "iter_manifest", lambda manifest: rows)
    monkeypatch.setattr(backend_api, "load_config", lambda path: {})
    monkeypatch.setattr(
        backend_api,
        "_video_context",
        lambda work_dir: (cards, videos, "ffmpeg", tmp_path / "source.pdf"),
    )

    def render(row, work_dir, config, card_dir, video_dir, ffmpeg, pdf_path):
        processed.append(row["id"])
        card_dir.mkdir(parents=True, exist_ok=True)
        video_dir.mkdir(parents=True, exist_ok=True)
        (card_dir / f'{row["id"]}.jpg').write_bytes(b"card")
        video_path = video_dir / f'{row["id"]}.mp4'
        video_path.write_bytes(b"video")
        return video_path

    monkeypatch.setattr(backend_api, "_render_video_row", render)
    monkeypatch.setattr(
        backend_api.blob_store,
        "put_file",
        lambda local_path, pathname: uploaded.append(pathname),
    )
    monkeypatch.setattr(backend_api, "status_summary", lambda work_dir: {"videos": 1, "selected": 2})

    result = backend_api.video(backend_api.MediaPayload(issue_key="2027-01", article_id="p002"))

    assert processed == ["p002"]
    assert uploaded == [
        "issues/2027-01/cards/p002.jpg",
        "issues/2027-01/videos/p002.mp4",
    ]
    assert result["items"] == [{"article_id": "p002", "reused": False}]
    assert result["stats"] == {"videos": 1, "selected": 2}


def test_pdf_upload_chunks_are_limited_and_scoped(monkeypatch):
    import backend_api
    from fastapi import HTTPException
    from fastapi.testclient import TestClient

    stored = {}
    monkeypatch.setattr(
        backend_api.blob_store,
        "put_bytes",
        lambda path, data, content_type=None: stored.update(
            path=path, data=data, content_type=content_type
        ),
    )

    path = backend_api.store_upload_chunk(
        "2026-08", "a" * 32, 0, 1, 9, b"%PDF-file"
    )
    assert path == "issues/2026-08/uploads/" + "a" * 32 + "/0000.part"
    assert stored == {
        "path": path,
        "data": b"%PDF-file",
        "content_type": "application/octet-stream",
    }
    response = TestClient(backend_api.app).post(
        "/api/upload/chunk",
        params={
            "issue_key": "2026-08",
            "upload_id": "c" * 32,
            "index": 0,
            "total_chunks": 1,
            "total_size": 9,
        },
        content=b"%PDF-file",
    )
    assert response.status_code == 200
    assert response.json() == {"uploaded": 1, "total": 1}

    for args in (
        ("2026-08", "../" + "a" * 29, 0, 1, 9, b"%PDF-file"),
        ("2026-08", "a" * 32, 0, 2, 9, b"%PDF-file"),
        ("2026-08", "a" * 32, 0, 1, 9, b"bad"),
        ("2026-08", "a" * 32, 0, 13, 51 * 1024 * 1024, b"%PDF-file"),
    ):
        try:
            backend_api.store_upload_chunk(*args)
        except HTTPException:
            pass
        else:
            raise AssertionError("invalid PDF chunk metadata was accepted")


def test_analyze_upload_assembles_and_cleans_chunks(monkeypatch):
    import backend_api

    upload_id = "b" * 32
    source = b"%PDF-file"
    deleted = []
    analyzed = {}
    monkeypatch.setattr(backend_api.blob_store, "get_bytes", lambda _path: source)
    monkeypatch.setattr(backend_api.blob_store, "delete_prefix", deleted.append)

    def analyze_pdf(_issue_key, _year, _month, _work_dir, pdf_path):
        analyzed["pdf"] = pdf_path.read_bytes()
        return {"issue_key": _issue_key}

    monkeypatch.setattr(backend_api, "analyze_pdf", analyze_pdf)
    result = backend_api.analyze_upload(
        backend_api.AnalyzeUploadPayload(
            issue_key="2026-08",
            upload_id=upload_id,
            total_size=len(source),
            total_chunks=1,
        )
    )

    assert result == {"issue_key": "2026-08"}
    assert analyzed["pdf"] == source
    assert deleted == [f"issues/2026-08/uploads/{upload_id}/"]
