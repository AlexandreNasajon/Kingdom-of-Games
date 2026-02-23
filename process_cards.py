import re
import inspect
import expanded_cards
from cards import CardTemplate
from enums import CardType, CardSubtype, Rarity

def parse_cards_md(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Split by "###" with optional space, handling start of string or newline
    blocks = re.split(r'(?:^|\n)\s*###\s*', content.strip())
    
    parsed_cards = []
    
    for block in blocks:
        lines = [l.strip() for l in block.split('\n') if l.strip()]
        if not lines:
            continue
            
        # Skip headers like "Units", "Relics" if they appear alone
        # Also skip intro text if it doesn't look like a card (check if lines[0] is a known header or empty)
        # But wait, split removed "### ". So lines[0] is just "Units" or "Card Name".
        
        if len(lines) == 1 and lines[0] in ["Units", "Relics", "Spells", "Supports"]:
            continue
            
        # If block is just intro text (no card properties and name doesn't look like a card?)
        # Heuristic: Card usually has Cost/Type/Rarity or effects.
        # But some cards are just Name and Effect.
        # Let's assume anything starting with ### was meant to be a card or section header.
        # We already filtered section headers.
        
        # Skip the very first block if it's before the first ###
        # In that case, lines[0] would be "KoG - AI" or similar.
        # If content starts with ###, first block is empty string.
        if "KoG - AI" in lines[0] or "Created by" in lines[0]:
             continue
            
        card_data = {
            "original_text": block,
            "name": lines[0],
            "subtype": None,
            "cost": 0,
            "stats": None,
            "rarity": "Common", # Default per user instruction
            "effects": [],
            "keywords": []
        }
        
        # Clean up Name (remove ### and (ID))
        # Remove leading ### and spaces
        raw_name_line = lines[0].strip()
        name = re.sub(r'^[#\s]+', '', raw_name_line)
        
        # Capture ID
        card_id = 0
        m_id = re.search(r'\((\d+)\)', raw_name_line)
        if m_id:
            card_id = int(m_id.group(1))
            
        # Remove trailing IDs (e.g. (001) (002)) recursively
        while re.search(r'\(\d+\)$', name):
            name = re.sub(r'\s*\(\d+\)$', '', name)
        card_data["name"] = name.strip()
        card_data["original_id"] = card_id
        
        # Check if name line has subtype (in plain text format)
        current_index = 1
        
        # Known subtypes
        known_subtypes = ["Rat", "Bird", "Beast", "Demon", "Merchant", "Soldier", "Noble", "Mage", "Angel", "Wurm", "Relic", "Support"]
        
        # Helper to strip bolding and dashes
        def clean_line(l):
            l = l.strip()
            # Remove leading bullet points
            if l.startswith("- "): l = l[2:]
            elif l.startswith("* "): l = l[2:]
            # Remove leading dash if strictly before bolding (e.g. -**Text)
            if l.startswith("-**"): l = l[1:]
            return l.strip()
            
        def clean_val(v):
            return v.replace('**', '').strip()

        # Iterate lines
        for i in range(current_index, len(lines)):
            line = lines[i]
            clean = clean_line(line)
            
            # Type: Subtype
            if "Type" in line:
                m_type = re.search(r'Type\**:\s*(.+)$', line, re.IGNORECASE)
                if m_type:
                    card_data["subtype"] = clean_val(m_type.group(1))
                    continue
                
            # Cost: 1
            if "Cost" in line:
                m_cost = re.search(r'Cost\**:\s*(\d+)', line, re.IGNORECASE)
                if m_cost:
                    card_data["cost"] = int(m_cost.group(1))
                    continue
                
            # Stats: 1/1
            m_stats = re.search(r'(\d+)/(\d+)', line)
            if m_stats and "Stats" in line:
                card_data["stats"] = (int(m_stats.group(1)), int(m_stats.group(2)))
                continue
            elif m_stats and i < 4: # Heuristic: stats usually early
                card_data["stats"] = (int(m_stats.group(1)), int(m_stats.group(2)))
                continue
                
            # Rarity
            if "Rarity" in line:
                 m_rarity = re.search(r'Rarity\**:\s*(\w+)', line, re.IGNORECASE)
                 if m_rarity:
                     card_data["rarity"] = m_rarity.group(1)
                     continue
            elif clean in ["Common", "Rare", "Epic", "Legendary", "Unique"]:
                card_data["rarity"] = clean
                continue
                
            # Keywords
            if "Keywords" in line:
                 m_kw = re.search(r'Keywords\**:\s*(.+)$', line, re.IGNORECASE)
                 if m_kw:
                     kws = [k.strip() for k in m_kw.group(1).split(',')]
                     card_data["keywords"].extend(kws)
                     continue
            
            # Plain Keywords check
            keywords_list = ["Fly", "Dash", "Overrun", "Tenacity", "Hire"]
            potential_keywords = [k.strip() for k in clean.split(',')]
            is_keyword_line = True
            valid_keywords = []
            for k in potential_keywords:
                k_clean = k.split('-')[0].strip().split(' ')[0]
                if k_clean in keywords_list or k.startswith("Hire"):
                    valid_keywords.append(k)
                else:
                    is_keyword_line = False
            
            if is_keyword_line and valid_keywords:
                card_data["keywords"].extend(valid_keywords)
                continue

            # Effects
            # Trigger: Description
            # Handle "**Trigger**: Description" or "Trigger - Description"
            
            # First clean the line of leading - and *
            # But keep inner structure
            
            # Check for "**Trigger**: " (or corrupted "Trigger**: ")
            m_bold_trig = re.match(r'(?:\*\*)?([^\*]+)\*\*:\s*(.+)$', clean)
            if m_bold_trig:
                card_data["effects"].append({"trigger": m_bold_trig.group(1), "description": m_bold_trig.group(2)})
                continue
                
            # Check for "Trigger - Description"
            m_plain_trig = re.match(r'^([A-Za-z/]+)\s*[-–]\s*(.+)$', clean)
            if m_plain_trig:
                card_data["effects"].append({"trigger": m_plain_trig.group(1), "description": m_plain_trig.group(2)})
                continue
                
            # Fallback: Passive
            # Ignore property-like lines that we might have missed
            if "Cost" in line or "Stats" in line or "Rarity" in line:
                continue
                
            # Check for plain subtype
            if clean in known_subtypes:
                card_data["subtype"] = clean
                continue
                
            if len(clean) > 1:
                card_data["effects"].append({"trigger": "Passive", "description": clean})

        parsed_cards.append(card_data)
        
    # Post-process: Merge duplicates (e.g. "Name" vs "Name 2")
    final_cards = []
    name_map = {} # Maps base name to index in final_cards
    
    for card in parsed_cards:
        # Determine if this is a variant
        name = card["name"]
        base_name = name
        is_variant = False
        
        # Check if name ends with " \d+"
        m_variant = re.search(r'^(.*?) \d+$', name)
        if m_variant:
             candidate_base = m_variant.group(1)
             
             # Only consider merging if this card is one of the suspicious late duplicates (ID > 234)
             # OR if the base name is already in our map and it looks like a repair.
             # But "Bird Draw 2" (ID 015) is valid.
             
             if card.get("original_id", 0) > 234:
                 # It's a late duplicate candidate
                 if candidate_base in name_map:
                     base_name = candidate_base
                     is_variant = True
             else:
                 # It's an early card (valid variant), treat as unique unless strict duplicate
                 pass
 
        # Check if base_name exists in our map
        if base_name in name_map and (base_name != name or is_variant):
            idx = name_map[base_name]
            existing = final_cards[idx]
            
            # Decide whether to replace existing with current
            should_replace = False
            
            if is_variant:
                # Variant usually implies a fixed version appended later
                should_replace = True
            elif card["subtype"] and not existing["subtype"]:
                should_replace = True
            elif len(card["effects"]) > len(existing["effects"]):
                should_replace = True
            
            # Special case: If names are identical (base_name == name), check strict duplicate
            if base_name == name and not should_replace:
                if card["subtype"] and not existing["subtype"]:
                    should_replace = True
                elif len(card["effects"]) > len(existing["effects"]):
                    should_replace = True
                
            if should_replace:
                # Keep the original name (base_name) but take content from current
                card["name"] = base_name
                final_cards[idx] = card
        else:
             # New card or first occurrence
             if is_variant:
                  # If we see "Name 2" (late) before "Name" (early)? Unlikely.
                  pass
             
             # Double check strict duplicate for same name
             if name in name_map:
                  idx = name_map[name]
                  existing = final_cards[idx]
                  if (card["subtype"] and not existing["subtype"]) or (len(card["effects"]) > len(existing["effects"])):
                      final_cards[idx] = card
             else:
                  name_map[name] = len(final_cards)
                  final_cards.append(card)
            
    parsed_cards = final_cards

    return parsed_cards

def generate_unique_name(card, index):
    # If name is already unique (not in generic list), keep it
    # Also strip existing IDs if present in the name field (though we stripped in parse)
    
    name = card["name"]
    # Check if name ends with a number (e.g. Rat 1) - keep it
    if re.search(r' \d+$', name):
        return name
    if name not in ["Rat", "Bird", "Beast", "Soldier", "Demon", "Merchant", "Noble", "Mage", "Angel", "Wurm", "Relic", "Relic - Equip"]:
        return name
    
    # Generate based on effect
    prefix = name.replace(" - Equip", "")
    
    if not card["effects"]:
        if card["keywords"]:
            return f"{prefix} {card['keywords'][0].split('-')[0]}"
        return f"{prefix} {index}"
        
    # Grab a key verb from the first effect
    # Prefer non-Passive effects for naming
    active_effects = [e for e in card["effects"] if e["trigger"] != "Passive"]
    if active_effects:
        desc = active_effects[0]["description"].lower()
    else:
        desc = card["effects"][0]["description"].lower()
        
    words = desc.split(' ')
    interesting = [w for w in words if len(w) > 3 and w not in ["card", "your", "with", "from", "this", "that", "have"]]
    suffix = interesting[0].title() if interesting else str(index)
    
    # Remove punctuation
    suffix = re.sub(r'[^\w\s]', '', suffix)
    
    return f"{prefix} {suffix}"

def main():
    cards = parse_cards_md("CARDS.md")
    
    # Post-process: Names, IDs, Rarity
    id_counter = 1
    
    used_names = {} # name -> count
    
    final_list = []
    
    for c in cards:
        # Rarity default Common
        if "rarity" not in c:
            c["rarity"] = "Common"
            
        # Name generation
        new_name = generate_unique_name(c, id_counter)
        
        # Ensure unique
        if new_name in used_names:
            used_names[new_name] += 1
            new_name = f"{new_name} {used_names[new_name]}"
        else:
            used_names[new_name] = 1
            
        c["name"] = new_name
        c["id"] = f"{id_counter:03d}"
        id_counter += 1
        
        final_list.append(c)
        
    # Write updated CARDS.md
    # User requested CARDS.md to be read-only, so we skip writing back to it.
    # with open("CARDS.md", "w", encoding="utf-8") as f:
    #     for c in final_list:
    #         # ... (writing logic skipped)
    #         pass
            
    # Generate Python objects file
    with open("generated_cards_data.py", "w", encoding="utf-8") as f:
        f.write("cards_data = [\n")
        for c in final_list:
            f.write("    {\n")
            f.write(f"        'id': '{c['id']}',\n")
            f.write(f"        'name': \"{c['name']}\",\n")
            f.write(f"        'cost': {c['cost']},\n")
            f.write(f"        'rarity': '{c['rarity']}',\n")
            if c['stats']:
                f.write(f"        'attack': {c['stats'][0]},\n")
                f.write(f"        'defense': {c['stats'][1]},\n")
            f.write(f"        'keywords': {c['keywords']},\n")
            f.write("        'effects': [\n")
            for e in c['effects']:
                if e['trigger'] == "Passive":
                    f.write(f"            {{'trigger': None, 'description': \"{e['description']}\"}},\n")
                else:
                    f.write(f"            {{'trigger': '{e['trigger']}', 'description': \"{e['description']}\"}},\n")
            f.write("        ]\n")
            f.write("    },\n")
        f.write("]\n")

    print(f"Processed {len(final_list)} cards.")

if __name__ == "__main__":
    main()
