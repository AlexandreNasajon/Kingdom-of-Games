"""
Image generation via Stable Horde — free, community-powered, no account required.
Uses the anonymous API key. A free account at stablehorde.net gives higher priority.
Set HORDE_API_KEY in .env (or leave unset) to use your own key.
"""

import io
import os
import time
import requests
from PIL import Image
from dotenv import load_dotenv

load_dotenv()

HORDE_API = "https://stablehorde.net/api/v2"
HORDE_KEY = os.getenv("HORDE_API_KEY", "0000000000")   # anonymous key works free
POLL_INTERVAL = 5   # seconds between status checks
MAX_WAIT = 300      # seconds before giving up


def generate_art_from_api(prompt: str, output_filename: str = "base_art.png") -> Image.Image:
    """
    Submit an image generation job to Stable Horde and wait for the result.
    Returns the PIL Image and saves it to output_filename.
    """
    # Submit
    resp = requests.post(
        f"{HORDE_API}/generate/async",
        headers={"apikey": HORDE_KEY, "Content-Type": "application/json"},
        json={
            "prompt": prompt,
            "params": {
                "width": 512,
                "height": 512,
                "steps": 25,
                "cfg_scale": 7.5,
                "n": 1,
            },
            "models": ["stable_diffusion"],
        },
        timeout=30,
    )

    if resp.status_code != 202:
        raise Exception(f"Horde submit failed: {resp.status_code} — {resp.text[:200]}")

    job_id = resp.json()["id"]
    print(f"  Job submitted ({job_id}). Waiting for result...")

    # Poll until done
    elapsed = 0
    while elapsed < MAX_WAIT:
        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

        chk = requests.get(f"{HORDE_API}/generate/check/{job_id}", timeout=15).json()
        pos = chk.get("queue_position", "?")
        done = chk.get("done", False)
        print(f"    queue pos: {pos} | done: {done} ({elapsed}s elapsed)")

        if done:
            result = requests.get(f"{HORDE_API}/generate/status/{job_id}", timeout=30).json()
            generation = result["generations"][0]

            if generation.get("censored"):
                raise Exception("Image was censored by Stable Horde. Try rephrasing the prompt.")

            img_url = generation["img"]
            img_bytes = requests.get(img_url, timeout=30).content
            image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            image.save(output_filename)
            return image

    raise Exception(f"Timed out after {MAX_WAIT}s waiting for Stable Horde job {job_id}")


def apply_pixel_style(
    image: Image.Image,
    pixel_size: int = 5,
    num_colors: int = 48,
    output_filename: str = "pixel_art.png",
) -> Image.Image:
    """
    Downscale → quantize → upscale to produce a crisp pixel-art look.
    """
    print("  Applying pixel art style...")
    small_w = max(1, image.width // pixel_size)
    small_h = max(1, image.height // pixel_size)

    small = image.resize((small_w, small_h), resample=Image.BILINEAR)
    small = small.quantize(colors=num_colors).convert("RGB")
    pixelated = small.resize(image.size, resample=Image.NEAREST)

    pixelated.save(output_filename)
    return pixelated


if __name__ == "__main__":
    prompt = (
        "a radiant fantasy warrior in golden armor standing on a desert dune, "
        "epic trading card illustration, vibrant colors, detailed"
    )
    try:
        base = generate_art_from_api(prompt, "api_art.png")
        apply_pixel_style(base, pixel_size=5, num_colors=48, output_filename="pixel_art.png")
        print("Done! Check api_art.png and pixel_art.png.")
    except Exception as e:
        print(f"Error: {e}")
