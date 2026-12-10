"""Generate QR codes from YouTube URLs for the December 2026 issue and update metadata / Excel."""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

import qrcode

from main import media_slug
from magazine_app import build_excel

ROOT = Path(__file__).resolve().parent
ISSUE_KEY = "2026-12"

DATA = [
    {"id": "full", "title": "December Full Magazine", "youtube_url": "https://youtu.be/BbbkDoe1kwA"},
    {"id": "p005", "title": "The Last Mile of Learning:", "youtube_url": "https://youtu.be/UBn84xgcXko"},
    {"id": "p008", "title": "Adding Skills, Multiplying Opportunities", "youtube_url": "https://youtu.be/ERwqkaEv2LA"},
    {"id": "p014", "title": "Communication:", "youtube_url": "https://youtu.be/PcPaAxGeGQg"},
    {"id": "p019", "title": "Reimagining Learning in the Age of AI", "youtube_url": "https://youtu.be/8JrOwtA2XR4"},
    {"id": "p024", "title": "New-Age Learning in the Corporate World", "youtube_url": "https://youtu.be/tnvG0MwckQo"},
    {"id": "p028", "title": "A Culture of Learning Begins with the Entrepreneur", "youtube_url": "https://youtu.be/8oL1eY6Npdo"},
    {"id": "p035", "title": "Reimagining Industry–Academia Partnerships for a Competitive India", "youtube_url": "https://youtu.be/D4bBWuxtj3I"},
    {"id": "p038", "title": "Ctrl + Alt + Upskill!", "youtube_url": "https://youtu.be/gFBPf-O54h4"},
    {"id": "p041", "title": "MCCIA’s Architecture of Enterprise Learning", "youtube_url": "https://youtu.be/2aaOI0GTOHs"},
    {"id": "p046", "title": "MDAS 2026 Connects Industry with Defence Procurement Opportunities", "youtube_url": "https://youtu.be/Z8yGggtQHAY"},
    {"id": "p049", "title": "In Memoriam: Mr. Prakash Jagtap", "youtube_url": "https://youtu.be/VdNqwuPnM_M"},
    {"id": "p050", "title": "Talent Stability is as Important as Talent Readiness", "youtube_url": "https://youtu.be/9eEdJulDqvU"},
    {"id": "p055", "title": "A $36 Sensor Could Help Keep Machines Running", "youtube_url": "https://youtu.be/37cAWmdazJg"},
]


def generate_qr_codes():
    dest_dirs = [
        ROOT / "work" / "qr_codes",
        ROOT / "work" / "_blob_store" / "issues" / ISSUE_KEY / "qr_codes",
    ]
    for d in dest_dirs:
        d.mkdir(parents=True, exist_ok=True)

    url_by_id = {}

    print(f"Generating QR codes for {len(DATA)} articles...")

    for item in DATA:
        title = item["title"]
        url = item["youtube_url"].strip()
        aid = item["id"]
        mslug = media_slug(title)
        url_by_id[aid] = url

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=2,
        )
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        for d in dest_dirs:
            out_file = d / f"{mslug}.png"
            img.save(out_file)

        print(f"  [QR] {mslug}.png -> {url}")

    links_file = ROOT / "work" / "youtube_links.csv"
    with open(links_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "title", "youtube_url"])
        writer.writeheader()
        for item in DATA:
            writer.writerow({"id": item["id"], "title": item["title"], "youtube_url": item["youtube_url"]})
    shutil.copy2(links_file, ROOT / "work" / "_blob_store" / "issues" / ISSUE_KEY / "youtube_links.csv")
    print("\nSaved youtube_links.csv")

    for meta_path in [
        ROOT / "work" / "youtube_metadata.csv",
        ROOT / "work" / "_blob_store" / "issues" / ISSUE_KEY / "youtube_metadata.csv",
    ]:
        if meta_path.exists():
            rows = []
            with open(meta_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames
                for r in reader:
                    r["youtube_url"] = url_by_id.get(r["id"], r.get("youtube_url", ""))
                    rows.append(r)
            try:
                with open(meta_path, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)
                print(f"Updated {meta_path}")
            except PermissionError as e:
                print(f"Skipped (locked): {meta_path} -> {e}")

    xlsx_path = ROOT / "work" / "Sampada_2026_12_YouTube.xlsx"
    meta_csv = ROOT / "work" / "youtube_metadata.csv"
    try:
        build_excel(meta_csv, xlsx_path, 12, 2026)
        shutil.copy2(xlsx_path, ROOT / "work" / "_blob_store" / "issues" / ISSUE_KEY / "Sampada_2026_12_YouTube.xlsx")
        print("Re-generated Sampada_2026_12_YouTube.xlsx with YouTube URLs")
    except PermissionError as e:
        print(f"Skipped Excel rebuild (file open/locked): {e}")


if __name__ == "__main__":
    generate_qr_codes()
