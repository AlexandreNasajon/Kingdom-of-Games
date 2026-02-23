import inspect
import expanded_cards
from cards import CardTemplate
from enums import CardType, Rarity

def format_card(card: CardTemplate) -> str:
    lines = []
    lines.append(f"### {card.name}")
    lines.append(f"- **ID:** {card.card_id}")
    lines.append(f"- **Type:** {card.card_type.name.title()}")
    lines.append(f"- **Subtype:** {card.subtype.name.title()}")
    lines.append(f"- **Cost:** {card.cost}")
    
    rarity_str = card.rarity.name.title() if hasattr(card.rarity, 'name') else str(card.rarity).title()
    lines.append(f"- **Rarity:** {rarity_str}")
    
    if card.card_type == CardType.UNIT:
        lines.append(f"- **Stats:** {card.base_attack}/{card.base_defense}")
        
    effects_desc = []
    for p in card.passives:
        effects_desc.append(f"**Passive:** {p.name}")
        
    # Start of complex effect description logic
    # Since effects are functions, we can't easily print them unless they have __doc__ or we map them.
    # For now, we'll use a placeholder or try to extract from source if possible (hard).
    # But wait, CardTemplate usually has effect descriptions? No, it has `effects` list of `Effect` objects.
    # The `Effect` object has `trigger` and `effect_fn`.
    # expanded_cards.py usually puts the description in the function name or docstring?
    # Actually, the user prompt said "name every card in the card.md file according to the name of the card that has its exact informations."
    # If I can't get the description, I might miss info.
    # But wait, `CardTemplate` has `flavor_text`.
    
    # Let's check if we can get a description.
    # In expanded_cards.py, I used helper functions like `gain_coins(1)`.
    # I didn't store the description string in CardTemplate.
    # This is a limitation. 
    # However, for documentation purposes, I can list the triggers.
    
    for e in card.effects:
        trigger = e.trigger.name.title()
        # Try to get function name
        fn_name = getattr(e.effect_fn, '__name__', 'Unknown Effect')
        effects_desc.append(f"**{trigger}:** {fn_name}")
        
    if effects_desc:
        lines.append(f"- **Effects:** {', '.join(effects_desc)}")
        
    if card.flavor_text:
        lines.append(f"- *{card.flavor_text}*")
        
    return "\n".join(lines)

def main():
    cards = []
    for name, obj in inspect.getmembers(expanded_cards):
        if isinstance(obj, CardTemplate) and not obj.is_token:
            cards.append(obj)
            
    # Sort by ID
    cards.sort(key=lambda c: c.card_id)
    
    # Count rarities
    commons = sum(1 for c in cards if c.rarity == Rarity.COMMON)
    rares = sum(1 for c in cards if c.rarity == Rarity.RARE)
    epics = sum(1 for c in cards if c.rarity == Rarity.EPIC)
    
    with open("CARDS.md", "w", encoding="utf-8") as f:
        f.write("# Kingdom of Games - Card Database\n\n")
        f.write(f"**Total Cards:** {len(cards)}\n")
        f.write(f"- Commons: {commons}\n")
        f.write(f"- Rares: {rares}\n")
        f.write(f"- Epics: {epics}\n\n")
        f.write("---\n\n")
        
        # Group by Type
        units = [c for c in cards if c.card_type == CardType.UNIT]
        relics = [c for c in cards if c.card_type == CardType.RELIC]
        spells = [c for c in cards if c.card_type == CardType.SUPPORT]
        
        if units:
            f.write("## Units\n\n")
            for c in units:
                f.write(format_card(c) + "\n\n")
                
        if relics:
            f.write("## Relics\n\n")
            for c in relics:
                f.write(format_card(c) + "\n\n")
                
        if spells:
            f.write("## Supports\n\n")
            for c in spells:
                f.write(format_card(c) + "\n\n")

    print(f"Generated CARDS.md with {len(cards)} cards.")

if __name__ == "__main__":
    main()
