import re
from collections import Counter

def analyze_cards_md():
    with open("cards.md", "r", encoding="utf-8") as f:
        content = f.read()

    # Split by card delimiter
    cards = content.split("### ###")
    effects = []
    triggers = []
    
    for card in cards:
        lines = card.split("\n")
        for line in lines:
            line = line.strip()
            # Match effect lines: "- - **Trigger**: Effect text"
            match = re.search(r"- - \*\*(.+?)\*\*:\s*(.+)", line)
            if match:
                trigger_text = match.group(1)
                effect_text = match.group(2)
                
                # Split multiple triggers "Enter/Death"
                parts = trigger_text.split("/")
                for p in parts:
                    triggers.append(p.strip())
                
                effects.append(effect_text)
            elif line.startswith("- - ") and "**" not in line:
                 # Passive/Keywords or continuation
                 effects.append(line[4:])

    print("Unique Triggers:", sorted(list(set(triggers))))
    print(f"Total Effects: {len(effects)}")
    
    effect_counts = Counter(effects)
    print("\nTop 20 Effects:")
    for eff, count in effect_counts.most_common(20):
        print(f"{count}: {eff}")

if __name__ == "__main__":
    analyze_cards_md()
