"""Batch generator for Sampada magazine automation."""
from __future__ import annotations

import csv
import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import backend_api
import job_state
from main import iter_manifest, load_config, metadata_and_script
from magazine_app import CONFIG_PATH


def run_issue(issue_key: str = "2026-11"):
    print(f"=== Starting generation for issue: {issue_key} ===")
    config = load_config(CONFIG_PATH)
    work_dir = backend_api.pull_issue(issue_key)
    manifest = work_dir / "manifest.csv"
    if not manifest.exists():
        raise FileNotFoundError(f"Manifest not found for issue {issue_key}")

    print("Generating/verifying scripts and metadata...")
    metadata_and_script(manifest, work_dir, config)
    backend_api.push_issue(issue_key, work_dir)

    rows = list(iter_manifest(manifest))
    total = len(rows)
    print(f"Total articles selected: {total}")
    job_state.start_job(issue_key, total=total)

    lock = time.monotonic

    # Run narration and video with 3 concurrent workers
    completed_count = 0
    errors = []

    def process_article(row):
        aid = row["id"]
        title = row["title"]
        try:
            print(f"  [START] {aid}: {title}")
            backend_api.run_article_job(issue_key, aid)
            print(f"  [DONE]  {aid}: {title}")
            return aid, None
        except Exception as exc:
            print(f"  [ERROR] {aid}: {title} -> {exc}")
            return aid, str(exc)

    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="sampada-gen") as executor:
        futures = {executor.submit(process_article, row): row for row in rows}
        for future in as_completed(futures):
            aid, err = future.result()
            completed_count += 1
            if err:
                errors.append((aid, err))
            print(f"Progress: {completed_count}/{total} ({(completed_count/total)*100:.1f}%)")

    # Check job status
    job = job_state.get_job(issue_key)
    print(f"Final job status in state: {job.get('status') if job else 'unknown'}")

    # Copy files from issue directory to root work/ directory for easy local access
    target_work = ROOT / "work"
    print(f"\nMirroring generated assets to {target_work}...")
    for sub in ("audio", "videos", "cards", "captions", "scripts"):
        src_sub = work_dir / sub
        dst_sub = target_work / sub
        if src_sub.exists():
            dst_sub.mkdir(parents=True, exist_ok=True)
            for item in src_sub.glob("*"):
                if item.is_file():
                    shutil.copy2(item, dst_sub / item.name)

    for fname in ("manifest.csv", "youtube_metadata.csv", "app_state.json"):
        src_f = work_dir / fname
        if src_f.exists():
            shutil.copy2(src_f, target_work / fname)

    # Copy generated xlsx
    for xlsx in work_dir.glob("*.xlsx"):
        shutil.copy2(xlsx, target_work / xlsx.name)
        print(f"Excel generated: {xlsx.name}")

    audio_files = list((target_work / "audio").glob("*.mp3"))
    video_files = list((target_work / "videos").glob("*.mp4"))
    caption_files = list((target_work / "captions").glob("*.srt"))

    print("\n" + "=" * 50)
    print("GENERATION SUMMARY:")
    print(f"  Audio files:    {len(audio_files)}")
    print(f"  Video files:    {len(video_files)}")
    print(f"  Captions (.srt):{len(caption_files)}")
    if errors:
        print(f"  Errors ({len(errors)}): {errors}")
    else:
        print("  All articles processed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    issue = sys.argv[1] if len(sys.argv) > 1 else "2026-11"
    run_issue(issue)

