"""
generate_cards_from_csv.py
──────────────────────────
Generate pixel-art card illustrations for every card in ALL_CARDS using
Stable Horde (free, community-powered GPUs, no account needed) and save
them to assets/cards/<CardName>.png.

Requirements:
  pip install pillow requests python-dotenv

Optional: set HORDE_API_KEY in .env for a free account key (higher priority).
Anonymous key works fine but may be slower.

Usage:
  python generate_cards_from_csv.py            # generate all missing images
  python generate_cards_from_csv.py --force    # regenerate even existing ones
"""

import os
import sys
import time

from cards import ALL_CARDS
from pixel_art_generator import generate_art_from_api, apply_pixel_style


OUTPUT_DIR = os.path.join("assets", "cards")
TEMP_FILE = "temp_api_art.png"


def safe_filename(name: str) -> str:
    safe = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_")).strip()
    return f"{safe}.png"


# ── Prompt builder ────────────────────────────────────────────────────────────

_SUBTYPE_THEMES = {
    "rat":        "a cunning rodent rogue in a shadowy tunnel, scattered coins",
    "rogue":      "a nimble cloaked rogue wielding twin daggers, mid-leap",
    "plant":      "a sentient magical plant with glowing petals and twisting vines",
    "golem":      "a towering ancient stone golem carved from weathered sandstone",
    "bug":        "a fantasy insect creature with gleaming chitin armor",
    "berserker":  "a raging warrior charging forward with wild eyes and raised weapon",
    "mage":       "an arcane spellcaster surrounded by swirling magical runes",
    "wurm":       "a colossal sand wurm rising from desert dunes, jaws wide",
    "angel":      "a radiant winged celestial being with a luminous halo",
    "merchant":   "a colorful bazaar merchant surrounded by exotic goods and coins",
    "spirit":     "an ethereal translucent spirit softly glowing in dim light",
    "beast":      "a powerful feral fantasy creature poised to strike",
    "soldier":    "an armored desert soldier in a heroic stance carrying a shield",
    "zombie":     "a skeletal animated warrior rising from ancient ruins",
    "noble":      "an elegantly dressed noble with a commanding presence",
    "dragon":     "a majestic scaled dragon with gleaming eyes and spread wings",
    "scout":      "a swift lightly armored scout in a crouched ready position",
    "knight":     "a heavily armored knight with a gleaming sword and shield",
    "demon":      "a powerful otherworldly entity with an imposing silhouette and dark aura",
    "bird":       "an exotic fantasy bird with brilliant plumage mid-flight",
}

_NAME_MODIFIERS = [
    (["quick", "fast", "hasty"],          "dynamic motion lines, sense of speed"),
    (["angel"],                            "holy light rays, celestial clouds backdrop"),
    (["demon", "fiend"],                   "dramatic dark smoke, smoldering embers"),
    (["rose", "garden"],                   "blooming roses and swirling petals"),
    (["desert", "sand", "dune", "nomad"], "sun-baked dunes, blazing amber sky"),
    (["guardian", "protector"],            "protective stance over a glowing relic"),
    (["hungry", "devourer", "ravager"],    "dust clouds, powerful charging stance"),
    (["poison", "venom"],                  "green luminescent droplets and mist"),
    (["fire", "flame", "blaze"],           "bright orange flames and heat shimmer"),
    (["ice", "frost", "frozen"],           "crystalline ice shards and cold mist"),
    (["shadow", "dark", "black"],          "deep shadows with a single dramatic light"),
    (["gold", "coin", "treasure"],         "glittering gold coins and ornate objects"),
    (["king", "crown", "throne"],          "ornate crown, royal regalia and banners"),
]

_STYLE = (
    "fantasy trading card illustration, pixel art style, "
    "vibrant colors, dramatic lighting, centered composition, "
    "clean crisp lines, detailed, 8-bit aesthetic"
)


def build_prompt(card) -> str:
    name = card.name
    nl = name.lower()
    subtype_val = getattr(getattr(card, "subtype", None), "value", "").lower()

    base = _SUBTYPE_THEMES.get(subtype_val, "a fantasy character in a desert trading card world")

    modifiers = []
    for keywords, mod in _NAME_MODIFIERS:
        if any(kw in nl for kw in keywords):
            modifiers.append(mod)

    parts = [f"{name} —", base]
    if modifiers:
        parts.append(", ".join(modifiers))
    parts.append(_STYLE)

    return " ".join(parts)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    force = "--force" in sys.argv
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    total = len(ALL_CARDS)
    skipped = 0
    generated = 0
    failed = 0

    for idx, card in enumerate(ALL_CARDS, 1):
        fname = safe_filename(card.name)
        out_path = os.path.join(OUTPUT_DIR, fname)

        if not force and os.path.exists(out_path):
            print(f"[{idx}/{total}] Skipping '{card.name}' (already exists)")
            skipped += 1
            continue

        prompt = build_prompt(card)
        print(f"[{idx}/{total}] Generating '{card.name}'...")

        try:
            base_image = generate_art_from_api(prompt, TEMP_FILE)
            apply_pixel_style(
                base_image,
                pixel_size=5,
                num_colors=48,
                output_filename=out_path,
            )
            print(f"  Saved -> {out_path}")
            generated += 1
            # Brief pause between jobs
            if idx < total:
                time.sleep(2)

        except Exception as e:
            print(f"  ERROR for '{card.name}': {e}")
            failed += 1

        finally:
            if os.path.exists(TEMP_FILE):
                try:
                    os.remove(TEMP_FILE)
                except OSError:
                    pass

    print(f"\nDone. Generated: {generated}  Skipped: {skipped}  Failed: {failed}")
    if failed:
        print("Re-run the script to retry failed cards.")


if __name__ == "__main__":
    main()
