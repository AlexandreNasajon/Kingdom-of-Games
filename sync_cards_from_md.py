import os
import re
from typing import Set
from deck_builder import CardLibrary
from cards import CardTemplate
from enums import CardType, CardSubtype, Rarity

MD_FILE = "cards.md"
GEN_FILE = "generated_cards.py"

PATTERNS = [
    re.compile(r"^\s*-\s*(.+?)\s*$"),
    re.compile(r"^\s*###\s+(.+?)\s*$"),
    re.compile(r"`([^`]+)`"),
    re.compile(r"^\|\s*([^|]+?)\s*\|")
]


def extract_names(md_path: str) -> Set[str]:
    names: Set[str] = set()
    with open(md_path, "r", encoding="utf-8") as f:
        for line in f:
            for pat in PATTERNS:
                for m in pat.finditer(line):
                    raw = m.group(1).strip()
                    if len(raw) < 2 or len(raw) > 64:
                        continue
                    names.add(raw)
    return names


def load_existing_names() -> Set[str]:
    CardLibrary.load()
    return set(c.name for c in CardLibrary.get_all_cards())


def normalize_identifier(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", name)
    if not s or s[0].isdigit():
        s = "CARD_" + s
    return s.upper()


def write_generated(names: Set[str]):
    header = "from cards import CardTemplate\nfrom enums import CardType, CardSubtype, Rarity\n"
    lines = [header]
    for n in sorted(names):
        var = normalize_identifier(n)
        line = (
            f"{var} = CardTemplate(name=\"{n}\", card_type=CardType.UNIT, subtype=CardSubtype.NULL, cost=1, "
            f"rarity=Rarity.COMMON, base_attack=1, base_defense=1)\n"
        )
        lines.append(line)
    with open(GEN_FILE, "w", encoding="utf-8") as f:
        f.writelines(lines)


def main():
    if not os.path.exists(MD_FILE):
        print("cards.md not found")
        return
    md_names = extract_names(MD_FILE)
    existing = load_existing_names()
    missing = {n for n in md_names if n not in existing}
    if not missing:
        print("All cards from cards.md are already included.")
        return
    write_generated(missing)
    CardLibrary._cards.clear()
    CardLibrary._by_name.clear()
    CardLibrary.load()
    print(f"Generated {len(missing)} missing cards into {GEN_FILE}.")

if __name__ == "__main__":
    main()