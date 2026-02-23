import re
import os

def parse_cards_md():
    with open("cards.md", "r", encoding="utf-8") as f:
        lines = f.readlines()

    cards = []
    current_card = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if line.startswith("### ###"):
            if current_card:
                cards.append(current_card)
            
            # ### ### Name (ID) or Name (ID) (ID)
            # Clean up the name and ID
            match = re.search(r"### ### (.+?) \((\d+)\)", line)
            if match:
                name = match.group(1).strip()
                card_id = match.group(2)
                current_card = {
                    "id": card_id,
                    "name": name,
                    "cost": 0,
                    "rarity": "Common",
                    "type": "Unit", # Default
                    "subtype": "Null",
                    "stats": (0, 0),
                    "passives": [],
                    "effects": []
                }
            else:
                # Fallback for weird formatting
                current_card = {"name": line, "effects": []}
                
        elif current_card:
            # Metadata
            if line.startswith("**Cost**:") or line.startswith("- **Cost**:"):
                m = re.search(r"Cost\**:\s*(\d+)", line, re.IGNORECASE)
                if m: current_card["cost"] = int(m.group(1))
            
            elif line.startswith("**Rarity**:") or line.startswith("- **Rarity**:"):
                m = re.search(r"Rarity\**:\s*(\w+)", line, re.IGNORECASE)
                if m: current_card["rarity"] = m.group(1)
                
            elif line.startswith("- **Stats**:"):
                m = re.search(r"Stats\**:\s*(\d+)\s*/\s*(\d+)", line, re.IGNORECASE)
                if m: current_card["stats"] = (int(m.group(1)), int(m.group(2)))
                
            elif line.startswith("- **Type**:"):
                m = re.search(r"Type\**:\s*(\w+)", line, re.IGNORECASE)
                if m: 
                    t_val = m.group(1)
                    if t_val.lower() in ["relic", "support", "unit"]:
                        current_card["type"] = t_val
                    else:
                        current_card["subtype"] = t_val
                        current_card["type"] = "Unit"
                
            elif "Keywords" in line:
                # - - **Keywords**: Fly, Dash
                m = re.search(r"Keywords\**:\s*(.+)", line, re.IGNORECASE)
                if m:
                    keywords = [k.strip() for k in m.group(1).split(",")]
                    current_card["passives"].extend(keywords)
            
            # Effects
            elif line.startswith("- - "):
                # Check for trigger
                trigger_match = re.search(r"- - \*\*(.+?)\*\*:\s*(.+)", line)
                if trigger_match:
                    triggers = trigger_match.group(1).split("/")
                    text = trigger_match.group(2)
                    for t in triggers:
                        current_card["effects"].append({"trigger": t.strip(), "text": text})
                else:
                    # Could be a passive or untriggered effect (assumed passive or Enter?)
                    text = line[4:].strip()
                    # Check for keywords in text
                    if text in ["Fly", "Dash", "Overrun", "Tenacity", "Hire", "Multi-Attack"]:
                        current_card["passives"].append(text)
                    else:
                        # Treat as Enter effect if not specified? Or generic text?
                        # For relics/supports, it might be the main effect
                        if current_card.get("type") in ["Relic", "Support"]:
                            # Supports usually have an "Ability" trigger implicit or explicit?
                            # Relics usually have generic effects or triggered
                            # For now, store as "None" trigger
                            current_card["effects"].append({"trigger": "None", "text": text})
                        else:
                            # Units with text usually imply Enter or Passive
                            # For this exercise, I'll store it and decide in generation
                            current_card["effects"].append({"trigger": "Enter", "text": text})

    if current_card:
        cards.append(current_card)
    return cards

def generate_python_code(cards):
    code = []
    
    # Headers
    # Remove imports and initialization since we are appending to header.py
    # code.append("from cards import CardTemplate, Effect, _u, _relic, _support")
    # code.append("from enums import CardType, CardSubtype, Rarity, TriggerType, PassiveEffect")
    # code.append("from effects_library import *") # We will put factories here
    # code.append("\nCARD_TEMPLATES = []\n")
    code.append("")
    
    for card in cards:
        c_id = card.get("id", "000")
        name = card.get("name", "Unknown")
        cost = card.get("cost", 0)
        rarity = card.get("rarity", "Common").upper()
        c_type = card.get("type", "Unit").upper()
        subtype = card.get("subtype", "NULL").upper()
        atk, df = card.get("stats", (0, 0))
        
        passives_list = []
        hire_cost = "None"
        for p in card.get("passives", []):
            if p.startswith("Hire"):
                # Parse Hire X
                m = re.search(r"Hire\s*(\d+)", p)
                if m:
                    hire_cost = m.group(1)
                else:
                    passives_list.append("PassiveEffect.HIRE")
            else:
                passives_list.append(f"PassiveEffect.{p.upper().replace('-', '_')}")
        
        passives_str = f"[{', '.join(passives_list)}]" if passives_list else "[]"
        
        effects_code = []
        for eff in card.get("effects", []):
            trig = eff["trigger"].upper().replace(" ", "_")
            if trig == "NONE":
                if c_type == "SUPPORT": trig = "ABILITY" # Default for support
                elif c_type == "RELIC": trig = "RELIC" # Custom for relic?
                else: trig = "ENTER"
            
            # Map text to function
            fn_call = map_text_to_function(eff["text"])
            if fn_call:
                effects_code.append(f"    Effect(TriggerType.{trig}, {fn_call}),")
        
        effects_str = "[\n" + "\n".join(effects_code) + "\n]" if effects_code else "[]"
        
        # Determine helper
        if c_type == "UNIT":
            code.append(f"# {name} ({c_id})")
            code.append(f"t = _u(\"{name}\", CardSubtype.{subtype}, {cost}, {atk}, {df}, Rarity.{rarity}, {passives_str}, {effects_str}, hire={hire_cost})")
            code.append(f"t.card_id = '{c_id}'")
            code.append("CARD_TEMPLATES.append(t)\n")
        elif c_type == "RELIC":
            code.append(f"# {name} ({c_id})")
            code.append(f"t = _relic(\"{name}\", {cost}, Rarity.{rarity}, {effects_str})")
            code.append(f"t.card_id = '{c_id}'")
            code.append("CARD_TEMPLATES.append(t)\n")
        elif c_type == "SUPPORT":
            code.append(f"# {name} ({c_id})")
            code.append(f"t = _support(\"{name}\", {cost}, Rarity.{rarity}, {effects_str})")
            code.append(f"t.card_id = '{c_id}'")
            code.append("CARD_TEMPLATES.append(t)\n")
            
    return "\n".join(code)

def map_text_to_function(text):
    text = text.lower().strip()
    
    # Simple regex mappings
    patterns = [
        (r"look at the top (\d+) cards?.*?add (\d+) to hand.*?send rest to deck (\w+)", "eff_impulse({0}, {1}, '{2}')"),
        (r"look at the top (\d+) cards?.*?add (\d+) to hand.*?send rest to (\w+)", "eff_impulse({0}, {1}, '{2}')"),
        (r"deploy a unit from your graveyard", "eff_deploy_graveyard()"),
        (r"deploy a unit with cost (\d+) or less from your graveyard", "eff_deploy_graveyard(cost_max={0})"),
        (r"opponent discards (\d+) cards?", "eff_discard_target({0}, target='opponent', random_discard=True)"),
        (r"discard (\d+) cards?", "eff_discard_target({0}, target='self')"),
        (r"discard a card", "eff_discard_target(1, target='self')"),
        (r"put a power counter on each ally unit", "eff_add_counter('power', 1, selector='ally_unit')"),
        (r"put a power counter on each other ally unit", "eff_add_counter('power', 1, selector='other_ally')"),
        (r"put a weak counter on each poisoned enemy", "eff_add_counter('weak', 1, selector='poisoned_enemy')"),
        (r"put (\d+) weak counters? on each enemy", "eff_add_counter('weak', {0}, selector='enemy_unit')"),
        (r"put a weak counter on each enemy", "eff_add_counter('weak', 1, selector='enemy_unit')"),
        (r"opponent discards (\d+) cards?", "eff_opp_discard({0})"),
        (r"reveal a (.+?) from your reserve and add it to hand", "eff_tutor_reserve('{0}')"),
        (r"put a power counter on this unit", "eff_add_power_self(1)"),
        (r"opponent loses (\d+) life", "eff_opp_lose_life({0})"),
        (r"return this unit to the hand", "eff_return_self()"),
        (r"draw (\d+) cards?", "eff_draw({0})"),
        (r"discard (\d+) cards?", "eff_discard({0})"),
        (r"gain (\d+) life", "eff_gain_life({0})"),
        (r"lose (\d+) life", "eff_lose_life({0})"),
        (r"deal (\d+) damage to an enemy", "eff_damage_enemy({0})"),
        (r"deal (\d+) damage", "eff_damage({0})"), # Generic, might need context
        (r"poison an enemy", "eff_poison_enemy()"),
        (r"paralyze an enemy", "eff_paralyze_enemy()"),
        (r"burn an enemy", "eff_burn_enemy()"),
        (r"dig (\d+)", "eff_dig({0})"),
        (r"gain (\d+) coins?", "eff_gain_coin({0})"),
        (r"make (a|an) (\d+)/(\d+) (.+?) token", "eff_make_token('{3}', {1}, {2}, 1)"),
        (r"make two (\d+)/(\d+) (.+?) tokens?", "eff_make_token('{3}', {1}, {2}, 2)"),
        (r"make three (\d+)/(\d+) (.+?) tokens?", "eff_make_token('{3}', {1}, {2}, 3)"),
        (r"destroy an enemy", "eff_destroy_enemy()"),
        (r"sacrifice a unit", "eff_sacrifice_unit()"),
        (r"add (\d+) power counters? to", "eff_add_power({0})"),
        (r"put (\d+) power counters? on", "eff_add_power({0})"),
    ]
    
    for pat, template in patterns:
        m = re.search(pat, text)
        if m:
            args = [m.group(i) for i in range(1, len(m.groups()) + 1)]
            # Convert numeric args to int
            clean_args = []
            for a in args:
                if a.isdigit(): clean_args.append(int(a))
                else: clean_args.append(a)
            
            # Format
            try:
                return template.format(*clean_args)
            except IndexError:
                return template # Fallback
                
    # Fallback to generic text
    text_clean = text.replace("\"", "\\\"")
    return f"eff_generic(\"{text_clean}\")"

if __name__ == "__main__":
    cards = parse_cards_md()
    print(f"Parsed {len(cards)} cards.")
    code = generate_python_code(cards)
    with open("generated_cards.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("Written to generated_cards.py")
