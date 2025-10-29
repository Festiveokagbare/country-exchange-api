# image_utils.py
from PIL import Image, ImageDraw, ImageFont
import os
from datetime import datetime
import io

# local path in container (writable on Cloud Run)
CACHE_DIR = os.path.join("/tmp", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)
SUMMARY_PATH = os.path.join(CACHE_DIR, "summary.png")

def create_summary_image(total, top_countries, refreshed_at_iso):
    W, H = 1200, 800
    img = Image.new("RGBA", (W, H), (255,255,255,255))
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("DejaVuSans-Bold.ttf", 40)
        font_body = ImageFont.truetype("DejaVuSans.ttf", 24)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    draw.text((40, 30), "Countries Summary", font=font_title, fill=(0,0,0))
    draw.text((40, 90), f"Total countries: {total}", font=font_body, fill=(0,0,0))
    draw.text((40, 130), f"Last refreshed at: {refreshed_at_iso}", font=font_body, fill=(0,0,0))
    draw.text((40, 190), "Top 5 by estimated GDP:", font=font_body, fill=(0,0,0))

    y = 230
    for idx, c in enumerate(top_countries, start=1):
        name = c.get("name")
        gdp = c.get("estimated_gdp")
        gdp_str = "N/A" if gdp is None else f"{gdp:,.2f}"
        draw.text((60, y), f"{idx}. {name} — {gdp_str}", font=font_body, fill=(0,0,0))
        y += 36

    img.save(SUMMARY_PATH)

    # Optionally upload to GCS if SUMMARY_BUCKET is set
    bucket_name = os.getenv("SUMMARY_BUCKET")
    if bucket_name:
        try:
            from google.cloud import storage
            client = storage.Client()
            bucket = client.bucket(bucket_name)
            blob = bucket.blob("summary.png")
            blob.upload_from_filename(SUMMARY_PATH, content_type="image/png")
            # you can also make it public or generate signed URL depending on your needs
        except Exception as e:
            # Don't fail the whole refresh if upload fails; log instead
            print("Failed to upload summary to GCS:", e)

    return SUMMARY_PATH
