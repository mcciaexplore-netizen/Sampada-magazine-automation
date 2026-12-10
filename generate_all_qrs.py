"""Generate QR codes from YouTube URLs and update metadata / Excel."""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

import qrcode
from PIL import Image

from main import media_slug
from magazine_app import build_excel

ROOT = Path(__file__).resolve().parent

DATA = [
    {
        "id": "p006",
        "title": "Courage to Light the Spark",
        "youtube_url": "https://youtu.be/nxqt43j5KeI",
        "audio_link": "https://drive.google.com/file/d/1Auh42tbnJH6b_WXt_d8CoxcLcCxxoyN0/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1fGLDC62EWa8xrx7jNaJhHGUTdIU3S1MX/view?usp=drive_link",
    },
    {
        "id": "p010",
        "title": "The Courage to Go Further – Jitendra Divgi",
        "youtube_url": "https://youtu.be/tJeAV295GXQ",
        "audio_link": "https://drive.google.com/file/d/1Pkt0Ad5mlETyk4bCscVmynnLjQJgvx3X/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/10WZQ57KY54gTIH9lUlZiLxGF92JsXIHg/view?usp=drive_link",
    },
    {
        "id": "p013",
        "title": "Powering Progress with Purpose – Ram Jogdand",
        "youtube_url": "https://youtu.be/poBigTbn3xM",
        "audio_link": "https://drive.google.com/file/d/13u-LV6INGwM-9MtdB7kG16DYJmxP6RkS/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1BglV3jBG5CaAxtjVndwhqFb1S7bB_cv2/view?usp=drive_link",
    },
    {
        "id": "p015",
        "title": "The Courage to Make Difficult Choices – Shilpa Pophale",
        "youtube_url": "https://youtu.be/obF8JgNIVhc",
        "audio_link": "https://drive.google.com/file/d/1wpxtlKxrYSn1z2HiT9RcK9AF0qX15b6P/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1Cs5CnV7On0Oh4hs_pSVFIHltgGWWh_zL/view?usp=drive_link",
    },
    {
        "id": "p018",
        "title": "A New Drive for Indian Technology – Deepak Jagdale",
        "youtube_url": "https://youtu.be/H8I-9T50QmI",
        "audio_link": "https://drive.google.com/file/d/1PZoWzN_N8utoVithCDEL_LsoDE8U1jvz/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1LncHJWgQl3McoZF-iGSmEcjh-rKOwu7K/view?usp=drive_link",
    },
    {
        "id": "p020",
        "title": "Engineering a Path Beyond the Familiar – Pravin Oswal",
        "youtube_url": "https://youtu.be/8HwpjjBY4Zk",
        "audio_link": "https://drive.google.com/file/d/1-0y3a7V-OzFv5xkcGtWgljZ7A7uVgDDp/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1Jgvemvk7AzOexNhd3HjJJGmYt1BiOdsk/view?usp=drive_link",
    },
    {
        "id": "p023",
        "title": "Dependable, Strong, Grounded: A Name that Says it All – Priya Barve",
        "youtube_url": "https://youtu.be/u5-DOh_79Vs",
        "audio_link": "https://drive.google.com/file/d/1oAHeCkgKRPFlwr4ohXCSHJ8aAcGi3E05/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1NbPA68AR2LCbG9lBYK5Iusp4VY69x7LU/view?usp=drive_link",
    },
    {
        "id": "p025",
        "title": "Defying Odds: Making a Mark in Global Banking – Ashish Katkar",
        "youtube_url": "https://youtu.be/bPukHywqz4A",
        "audio_link": "https://drive.google.com/file/d/1JELL0eSJrS5lYQ8VazlRA9Xd4-di4Ix3/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1ijrvCvLaQe-SKrygz2nNyDfR_yK0msyw/view?usp=drive_link",
    },
    {
        "id": "p028",
        "title": "Pushing Limits: Lighting New Paths in Pharma – Sujith Nair",
        "youtube_url": "https://youtu.be/cdpNZIDKWbk",
        "audio_link": "https://drive.google.com/file/d/1kUA7mvYifrOtR08YDzc6cWxSe2KwnBoE/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1b8oEHPo4Aw1ZA1dj2aRIkO7SuGRJ1RW2/view?usp=drive_link",
    },
    {
        "id": "p030",
        "title": "Thinking Ahead: Turning Ideas into Impact – Dr. Sachin Bhide",
        "youtube_url": "https://youtu.be/-BZxgwrY1M8",
        "audio_link": "https://drive.google.com/file/d/1jIjrYg9qkKndVWtspqK2f2O8lxMaW2pN/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1kWXs6HU6EkGQoSL3a1X79O5eCKbbU-Xa/view?usp=drive_link",
    },
    {
        "id": "p033",
        "title": "Reading People: The Consultant Who Stays – Richie Agarwal",
        "youtube_url": "https://youtu.be/VBB-L-2D_pw",
        "audio_link": "https://drive.google.com/file/d/1UEmdDjuPV1X-zKgzuJY2pUyDoDItHVpf/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1iwMnkIrhSFMng1s_d--SehtwIukTjRZp/view?usp=drive_link",
    },
    {
        "id": "p036",
        "title": "The Deccan Tiger Roars",
        "youtube_url": "https://youtu.be/iAt765Fez9U",
        "audio_link": "https://drive.google.com/file/d/1tk3xFAmzRKVFmH3hVmiM38uuygbmdFFt/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1FdEKGxerfTW7gMBGCs66cHwR9JtCvMWr/view?usp=drive_link",
    },
    {
        "id": "p038",
        "title": "The Architects of Maharashtra’s Industrial Spirit: Inside the MCCIA Annual Awards",
        "youtube_url": "https://youtu.be/NG99bG7CI9g",
        "audio_link": "https://drive.google.com/file/d/1YuH_2lowBMNKdR3w0iJuN67B_-OI32P7/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1iKU37_cwbAXar5Dwsm4V1A3HmAkZKgPM/view?usp=drive_link",
    },
    {
        "id": "p040",
        "title": "Organic Summit Calls for Stronger Farmer Support and Credible Market Systems",
        "youtube_url": "https://youtu.be/r-vfVoKFKqA",
        "audio_link": "https://drive.google.com/file/d/1_RKtQSOIsE7cjKOOVLJ6ICHEhbjRU8dQ/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1GtWZgHpyosc9ODNnAdfjqeghMUylfyt9/view?usp=drive_link",
    },
    {
        "id": "p043",
        "title": "Pune’s Semiconductor Ambitions Gain Momentum",
        "youtube_url": "https://youtu.be/gbVVbFU8Myw",
        "audio_link": "https://drive.google.com/file/d/1S5Bid0xfbSODpifgNcRr4eL3Y-nUMFnO/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1hE1yZK3aU31aW1YFsF03VD5wMlLPjUWG/view?usp=drive_link",
    },
    {
        "id": "p046",
        "title": "Horticulture Industry Connect 2026 Focuses on Climate Resilience and Technology Adoption",
        "youtube_url": "https://youtu.be/qfeEiw5BISo",
        "audio_link": "https://drive.google.com/file/d/1Hl3qI2QZAKHiRgMGQJRHDS6glu3noOc3/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/14gPcXI9rVrE9WwBpr938buMFh3YVowzM/view?usp=drive_link",
    },
    {
        "id": "p048",
        "title": "MCCIA Hosts German, Russian Diplomatic Engagements in Pune",
        "youtube_url": "https://youtu.be/Av2uhMOQMEI",
        "audio_link": "https://drive.google.com/file/d/1r3FAKu_K1vIk8h-ha_787mHJJu8C1sXC/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1frpS-hEUfc3b-RrOsdd07H63Oe7j_5td/view?usp=drive_link",
    },
    {
        "id": "p049",
        "title": "MCCIA, MSEDCL Discuss Power Supply Issues in Pune’s Industrial Belts",
        "youtube_url": "https://youtu.be/FoEiNmI70Xc",
        "audio_link": "https://drive.google.com/file/d/1o1Hi6PznhQSYYdn1YoHFKSN1HSHgIQS9/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1Ztz5BS7eKYgYtgVEJ7HoC0SJRUg1GnaX/view?usp=drive_link",
    },
    {
        "id": "p051",
        "title": "The Culture Factor in Business Success",
        "youtube_url": "https://youtu.be/KdQ6CQot9j8",
        "audio_link": "https://drive.google.com/file/d/17HfHUewjRhB-FKq3Yo0DFtTmzN9DtQ4_/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1lcJ_igGsD7mLYnUz1s22jb7A9NQ6wTJA/view?usp=drive_link",
    },
    {
        "id": "p053",
        "title": "Kautilya’s Blueprint for Business Growth – Sankalp Chandelkar",
        "youtube_url": "https://youtu.be/Lb9Y8c_KINc",
        "audio_link": "https://drive.google.com/file/d/19fpXVv58y7BUuRFpwuO6e-AMPHF7dMCS/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1WRTdkSYn3ShOIXukgukjSi9il37cCi1T/view?usp=drive_link",
    },
    {
        "id": "p057",
        "title": "New Technique Could Recover Valuable Metal Powders",
        "youtube_url": "https://youtu.be/onC3Dw7mars",
        "audio_link": "https://drive.google.com/file/d/1Nyy8jiply6hU0JbtpILLqQEa95h8py8s/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1KAQjj_8jM6WnGQ08M7MTQplkE6bMHnBv/view?usp=drive_link",
    },
    {
        "id": "p058",
        "title": "Off the Assembly Line",
        "youtube_url": "https://youtu.be/GtEmfDWuH-k",
        "audio_link": "https://drive.google.com/file/d/1UXScYloLzoyi84dCy7y-aTkcamqVkLi2/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1t9Fz3CmOY4Krgn1HW46daIJFNptXd0vO/view?usp=drive_link",
    },
    {
        "id": "p059",
        "title": "Something in Your Eye? Don’t Rub!",
        "youtube_url": "https://youtu.be/-BZxgwrY1M8",
        "audio_link": "https://drive.google.com/file/d/1V1m6rRQzsMjq4I_EPzk4rVoQDX_4lYd7/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1KCxUvrfZPUoQlJGgpiR2-i9wYPmElo9H/view?usp=drive_link",
    },
    {
        "id": "full",
        "title": "November Full Magazine",
        "youtube_url": "https://youtu.be/EIeM31Ziza4",
        "audio_link": "https://drive.google.com/file/d/1dkKFi2-o-cTuPvujIuJK9_JFWRDKq0PP/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1YAjl1ZdlN28S4uDzgQ8YEzBwnRJZCQ3c/view?usp=drive_link",
    },
    {
        "id": "p004",
        "title": "Celebrating the Spirit of Entrepreneurship",
        "youtube_url": "https://youtu.be/tZnoWNAb85Y",
        "audio_link": "https://drive.google.com/file/d/1ZlX5NfNZHw2uvWwSd5e2ktJxWH9nDj1x/view?usp=drive_link",
        "video_link": "https://drive.google.com/file/d/1q2TL3POoEAn7y5cPjaR9mBE_4INi1MdH/view?usp=drive_link",
    },
]


def generate_qr_codes():
    dest_dirs = [
        ROOT / "work" / "qr_codes",
        ROOT / "work" / "_blob_store" / "issues" / "2026-11" / "qr_codes",
    ]
    for d in dest_dirs:
        d.mkdir(parents=True, exist_ok=True)

    url_by_id = {}
    url_by_slug = {}

    print(f"Generating QR codes for {len(DATA)} articles...")

    for item in DATA:
        title = item["title"]
        url = item["youtube_url"].strip()
        aid = item["id"]
        mslug = media_slug(title)

        url_by_id[aid] = url
        url_by_slug[mslug] = url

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

    # Write youtube_links.csv
    links_file = ROOT / "work" / "youtube_links.csv"
    with open(links_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "title", "youtube_url"])
        writer.writeheader()
        for item in DATA:
            writer.writerow({"id": item["id"], "title": item["title"], "youtube_url": item["youtube_url"]})
    shutil.copy2(links_file, ROOT / "work" / "_blob_store" / "issues" / "2026-11" / "youtube_links.csv")
    print(f"\nSaved youtube_links.csv")

    # Update youtube_metadata.csv with youtube_url
    for meta_path in [
        ROOT / "work" / "youtube_metadata.csv",
        ROOT / "work" / "_blob_store" / "issues" / "2026-11" / "youtube_metadata.csv",
    ]:
        if meta_path.exists():
            rows = []
            with open(meta_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames
                for r in reader:
                    r["youtube_url"] = url_by_id.get(r["id"], r.get("youtube_url", ""))
                    rows.append(r)
            with open(meta_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            print(f"Updated {meta_path.name}")

    # Re-build Excel
    xlsx_path = ROOT / "work" / "Sampada_2026_11_YouTube.xlsx"
    meta_csv = ROOT / "work" / "youtube_metadata.csv"
    build_excel(meta_csv, xlsx_path, 11, 2026)
    shutil.copy2(xlsx_path, ROOT / "work" / "_blob_store" / "issues" / "2026-11" / "Sampada_2026_11_YouTube.xlsx")
    print("Re-generated Sampada_2026_11_YouTube.xlsx with YouTube URLs and QR links")


if __name__ == "__main__":
    generate_qr_codes()
