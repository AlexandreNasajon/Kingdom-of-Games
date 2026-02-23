import csv
import re
from typing import List, Dict, Tuple
from enums import CardSubtype, Rarity, CardType, PassiveEffect, TriggerType, ActionType, Zone, Phase, StatusEffect

# Helper to map CSV text to Python code for effects
def parse_effect_behavior(description: str) -> str:
    if not description: return "eff_generic('')"
    desc_lower = description.lower()
    
    found_effects = []

    # --- NEW SPECIFIC MAPPINGS ---
    if "sacrifice cost 5+ to deploy" in desc_lower:
        found_effects.append("eff_sacrifice_unit_cost(1, 5)")
        desc_lower = desc_lower.replace("sacrifice cost 5+ to deploy", "")

    if "ally wurms have overrun and tenacity and dash" in desc_lower:
        found_effects.append("eff_grant_passive_subtype(CardSubtype.WURM, [PassiveEffect.OVERRUN, PassiveEffect.TENACITY, PassiveEffect.DASH])")
        desc_lower = desc_lower.replace("ally wurms have overrun and tenacity and dash", "")

    if "make three tokens" in desc_lower:
        # Assuming Wurm context based on card analysis
        found_effects.append("eff_repeat(3, eff_make_token('Wurm Token', CardSubtype.WURM, 3, 3, []))")
        desc_lower = desc_lower.replace("make three tokens", "")

    if "put 3 counters on all ally wurms" in desc_lower:
        found_effects.append("eff_add_counter('power', 3, target='all_allies', subtype=CardSubtype.WURM)")
        desc_lower = desc_lower.replace("put 3 counters on all ally wurms", "")

    if "equipped unit has tenacity and +1/+1 per card in hand" in desc_lower:
        found_effects.append("eff_grant_passive_to_equipped(PassiveEffect.TENACITY)")
        found_effects.append("eff_buff_equipped_per_hand(1, 1)")
        desc_lower = desc_lower.replace("equipped unit has tenacity and +1/+1 per card in hand", "")

    if "put value counter then may sacrifice for coins" in desc_lower:
        found_effects.append("eff_add_counter_may_sacrifice('value', 'coins', 1)")
        desc_lower = desc_lower.replace("put value counter then may sacrifice for coins", "")

    if "make plant" in desc_lower:
        found_effects.append("eff_make_token('Plant Token', CardSubtype.PLANT, 0, 1, [PassiveEffect.DEFENDER])")
        desc_lower = desc_lower.replace("make plant", "")

    if "allies immune to status/weak" in desc_lower:
        found_effects.append("eff_immune_status_weak()")
        desc_lower = desc_lower.replace("allies immune to status/weak", "")

    if "no max hand size. win on empty draw" in desc_lower:
        found_effects.append("eff_no_max_hand_win_empty()")
        desc_lower = desc_lower.replace("no max hand size. win on empty draw", "")

    if "make tokens (1 or 3 if not hired)" in desc_lower:
        found_effects.append("eff_make_tokens_conditional('Soldier Token', CardSubtype.SOLDIER, 1, 1, [], 1, 3, 'not_hired')")
        desc_lower = desc_lower.replace("make tokens (1 or 3 if not hired)", "")

    if "put counters (1 unit or 3 if not hired)" in desc_lower:
        found_effects.append("eff_add_counters_conditional(1, 3, 'not_hired')")
        desc_lower = desc_lower.replace("put counters (1 unit or 3 if not hired)", "")
        
    if "check unit count for destroy/draw/win" in desc_lower:
        found_effects.append("eff_check_unit_count_action('destroy_draw_win')")
        desc_lower = desc_lower.replace("check unit count for destroy/draw/win", "")

    if "find unit with attack effect in top 5" in desc_lower:
        found_effects.append("eff_search_top_deck(5, 'attack_effect')")
        desc_lower = desc_lower.replace("find unit with attack effect in top 5", "")

    if "find unit with enter effect in top 5" in desc_lower:
        found_effects.append("eff_search_top_deck(5, 'enter_effect')")
        desc_lower = desc_lower.replace("find unit with enter effect in top 5", "")

    if "opponent discards and loses 3" in desc_lower:
        found_effects.append("eff_opp_discard_lose(1, 3)")
        desc_lower = desc_lower.replace("opponent discards and loses 3", "")

    if "opponent sacrifices and loses 3" in desc_lower:
        found_effects.append("eff_opp_sacrifice_lose(1, 3)")
        desc_lower = desc_lower.replace("opponent sacrifices and loses 3", "")
        
    if "each player discards a card" in desc_lower:
        found_effects.append("eff_each_player_discard(1)")
        desc_lower = desc_lower.replace("each player discards a card", "")
        
    if "status all enemies" in desc_lower:
        found_effects.append("eff_status_all_enemies(StatusEffect.POISONED)")
        desc_lower = desc_lower.replace("status all enemies", "")
        
    if "gain coins per enemy destroyed" in desc_lower:
        found_effects.append("eff_gain_resource_per_enemy_destroyed('coins')")
        desc_lower = desc_lower.replace("gain coins per enemy destroyed", "")
        
    if "rewards for low activity" in desc_lower:
        found_effects.append("eff_closure_low_resources_reward()")
        desc_lower = desc_lower.replace("rewards for low activity", "")
        
    if "deploy unit from hand for free" in desc_lower:
        found_effects.append("eff_deploy_from_hand_free()")
        desc_lower = desc_lower.replace("deploy unit from hand for free", "")
        
    if "sacrifice unit to deploy from reserve" in desc_lower:
        found_effects.append("eff_sacrifice_to_deploy_reserve()")
        desc_lower = desc_lower.replace("sacrifice unit to deploy from reserve", "")
        
    if "reveal x from top of deck then deploy each unit with cost x or less" in desc_lower:
        found_effects.append("eff_reveal_deploy_cost_x()")
        desc_lower = desc_lower.replace("reveal x from top of deck then deploy each unit with cost x or less and discard the rest.", "")
        
    if "send a card from a graveyard to deck bottom" in desc_lower:
        found_effects.append("eff_graveyard_to_deck_bottom()")
        desc_lower = desc_lower.replace("send a card from a graveyard to deck bottom", "")

    if "make 3 soldiers" in desc_lower:
        found_effects.append("eff_repeat(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []))")
        desc_lower = desc_lower.replace("make 3 soldiers", "")

    if "3 soldiers/7 life" in desc_lower:
         found_effects.append("eff_repeat(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []))")
         found_effects.append("eff_heal_self(7)")
         desc_lower = desc_lower.replace("3 soldiers/7 life", "")

    if "attack 3+ times to make soldier" in desc_lower:
        found_effects.append("eff_if_attack_count(3, eff_make_token('Soldier Token', CardSubtype.SOLDIER, 1, 1, []))")
        desc_lower = desc_lower.replace("attack 3+ times to make soldier", "")

    if "ally tokens gain +2/+2" in desc_lower:
        found_effects.append("eff_buff_target(2, 2, [], target='all_tokens')")
        desc_lower = desc_lower.replace("ally tokens gain +2/+2", "")

    if "ally wurms have overrun, tenacity, dash" in desc_lower:
        found_effects.append("eff_give_subtype_passive(CardSubtype.WURM, PassiveEffect.OVERRUN)")
        found_effects.append("eff_give_subtype_passive(CardSubtype.WURM, PassiveEffect.TENACITY)")
        found_effects.append("eff_give_subtype_passive(CardSubtype.WURM, PassiveEffect.DASH)")
        desc_lower = desc_lower.replace("ally wurms have overrun, tenacity, dash", "")
        
    if "ally units have tenacity overrun fly and +3/+3" in desc_lower:
        found_effects.append("eff_buff_target(3, 3, [PassiveEffect.TENACITY, PassiveEffect.OVERRUN, PassiveEffect.FLY], target='all_allies')")
        desc_lower = desc_lower.replace("ally units have tenacity overrun fly and +3/+3", "")
        
    if "ally units +3/+3" in desc_lower:
        found_effects.append("eff_buff_target(3, 3, [], target='all_allies')")
        desc_lower = desc_lower.replace("ally units +3/+3", "")

    if "add card from reserve to hand" in desc_lower:
        found_effects.append("eff_reserve_to_hand(1)")
        desc_lower = desc_lower.replace("add card from reserve to hand.", "")

    
    # --- COMPLEX/CONDITIONAL EFFECTS (Processed first to avoid double counting) ---
    
    # Specific Complex Case: "Sacrifice another unit: each opponent sacrifices a unit and each player loses 1 life"
    if "sacrifice another unit: each opponent sacrifices a unit and each player loses 1 life" in desc_lower:
        found_effects.append("eff_sacrifice_unit(1, target='another')")
        found_effects.append("eff_force_sacrifice_target('opponent')")
        found_effects.append("eff_damage_all_players(1)")
        desc_lower = desc_lower.replace("sacrifice another unit: each opponent sacrifices a unit and each player loses 1 life", "")
    
    # If control subtype
    if re.search(r"if you control (\d+) or more (.+?)s?:", desc_lower) or re.search(r"if you control (\d+) or more (.+?)s? gain", desc_lower):
        m = re.search(r"if you control (\d+) or more (.+?)s?(?::| gain)", desc_lower)
        count = int(m.group(1))
        sub_str = m.group(2).lower()
        sub_enum = "None"
        if "merchant" in sub_str: sub_enum = "CardSubtype.MERCHANT"
        elif "soldier" in sub_str: sub_enum = "CardSubtype.SOLDIER"
        elif "demon" in sub_str: sub_enum = "CardSubtype.DEMON"
        elif "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        
        inner_eff = "eff_generic('Condition Met')"
        if "gain 1 coin" in desc_lower:
            inner_eff = "eff_gain_coins(1)"
        elif "draw 1 card" in desc_lower:
            inner_eff = "eff_draw(1)"
            
        found_effects.append(f"eff_if_control_subtype({sub_enum}, {count}, {inner_eff})")
        # Remove matched text to prevent double counting
        desc_lower = desc_lower.replace(m.group(0), "")
        if "gain 1 coin" in desc_lower: desc_lower = desc_lower.replace("gain 1 coin", "")
        if "draw 1 card" in desc_lower: desc_lower = desc_lower.replace("draw 1 card", "")

    # Foreach Graveyard
    if re.search(r"for each (.+?) in your graveyard", desc_lower):
        m = re.search(r"for each (.+?) in your graveyard", desc_lower)
        sub_str = m.group(1).lower()
        sub_enum = "None"
        if "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        
        if "put a power counter" in desc_lower:
            found_effects.append(f"eff_foreach_graveyard({sub_enum}, eff_add_counter('power', 1, 'self'))")
            desc_lower = desc_lower.replace("put a power counter", "")
        elif "opponent loses 1 life" in desc_lower:
            found_effects.append(f"eff_foreach_graveyard({sub_enum}, eff_damage_target(1))")
            desc_lower = desc_lower.replace("opponent loses 1 life", "")
            
        desc_lower = desc_lower.replace(m.group(0), "")

    # Conditional Lost Life
    if "if you lost" in desc_lower and "life this turn" in desc_lower:
        inner_eff = "eff_generic('Condition Met')"
        if "draw 1 card" in desc_lower:
            inner_eff = "eff_draw(1)"
            desc_lower = desc_lower.replace("draw 1 card", "")
        elif "gain 1 coin" in desc_lower:
            inner_eff = "eff_gain_coins(1)"
            desc_lower = desc_lower.replace("gain 1 coin", "")
        elif "sacrifices a unit" in desc_lower:
            inner_eff = "eff_force_sacrifice_target('opponent')"
            desc_lower = desc_lower.replace("sacrifices a unit", "")
        elif "opponent discards 1 card" in desc_lower:
            inner_eff = "eff_discard_target(1, target='opponent')"
            desc_lower = desc_lower.replace("opponent discards 1 card", "")
            
        found_effects.append(f"eff_if_lost_life_turn({inner_eff})")
        # Remove trigger text
        m = re.search(r"if you lost.*?life this turn:?", desc_lower)
        if m: desc_lower = desc_lower.replace(m.group(0), "")

    # Foreach Ally
    if re.search(r"for each (?:other )?ally (.+?):", desc_lower):
        m = re.search(r"for each (?:other )?ally (.+?):", desc_lower)
        sub_str = m.group(1).lower()
        sub_enum = "None"
        if "plant" in sub_str: sub_enum = "CardSubtype.PLANT"
        elif "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        
        if "gain 1 life" in desc_lower:
            found_effects.append(f"eff_foreach_ally({sub_enum}, eff_heal_self(1))")
            desc_lower = desc_lower.replace("gain 1 life", "")
        elif "draw 1 card" in desc_lower:
            found_effects.append(f"eff_foreach_ally({sub_enum}, eff_draw(1))")
            desc_lower = desc_lower.replace("draw 1 card", "")
            
        desc_lower = desc_lower.replace(m.group(0), "")

    # --- REGEX MAPPINGS ---

    # Tokens (Improved)
    if re.search(r"make (?:a |an |two |three )?(\d+)/(\d+) (.+?)(?: tokens?)?(?:$| and|\.|,)", desc_lower):
        matches = re.finditer(r"make (?:a |an |two |three )?(\d+)/(\d+) (.+?)(?: tokens?)?(?:$| and|\.|,)", desc_lower)
        for m in matches:
            atk, def_val, sub_raw = m.group(1), m.group(2), m.group(3)
            sub_clean = sub_raw.replace("token", "").strip()
            
            sub_enum = "CardSubtype.SOLDIER"
            if "bird" in sub_clean: sub_enum = "CardSubtype.BIRD"
            elif "beast" in sub_clean: sub_enum = "CardSubtype.BEAST"
            elif "plant" in sub_clean: sub_enum = "CardSubtype.PLANT"
            elif "wurm" in sub_clean: sub_enum = "CardSubtype.WURM"
            elif "angel" in sub_clean: sub_enum = "CardSubtype.ANGEL"
            
            passives_code = "[]"
            if "fly" in desc_lower: passives_code = "[PassiveEffect.FLY]"
            
            count = 1
            if "two" in m.group(0): count = 2
            elif "three" in m.group(0): count = 3
            
            if count == 1:
                found_effects.append(f"eff_make_token('{sub_clean.capitalize()} Token', {sub_enum}, {atk}, {def_val}, {passives_code})")
            else:
                found_effects.append(f"eff_repeat({count}, eff_make_token('{sub_clean.capitalize()} Token', {sub_enum}, {atk}, {def_val}, {passives_code}))")

    # Static Passives/Buffs
    if re.search(r"ally (.+?)s? have (.+)", desc_lower):
        m = re.search(r"ally (.+?)s? have (.+)", desc_lower)
        sub_str = m.group(1).lower()
        passive_str = m.group(2).lower()
        
        sub_enum = "None"
        if "soldier" in sub_str: sub_enum = "CardSubtype.SOLDIER"
        elif "beast" in sub_str: sub_enum = "CardSubtype.BEAST"
        
        passive_enum = "None"
        if "tenacity" in passive_str: passive_enum = "PassiveEffect.TENACITY"
        elif "overrun" in passive_str: passive_enum = "PassiveEffect.OVERRUN"
        
        if sub_enum != "None" and passive_enum != "None":
            found_effects.append(f"eff_give_subtype_passive({sub_enum}, {passive_enum})")

    if re.search(r"enemy units have -(\d+)/-(\d+)", desc_lower):
        m = re.search(r"enemy units have -(\d+)/-(\d+)", desc_lower)
        atk_pen = m.group(1)
        def_pen = m.group(2)
        found_effects.append(f"eff_static_debuff_enemies({atk_pen}, {def_pen})")

    if re.search(r"while you control another (.+?), this unit gets \+(\d+)/\+(\d+)", desc_lower):
        m = re.search(r"while you control another (.+?), this unit gets \+(\d+)/\+(\d+)", desc_lower)
        sub_str = m.group(1).lower()
        atk = m.group(2)
        def_val = m.group(3)
        found_effects.append(f"eff_while_control_buff_self('{sub_str}', {atk}, {def_val})")

    # Costs/Payments
    if re.search(r"exhaust this unit: gain (\d+) (coin|card)s?", desc_lower):
        m = re.search(r"exhaust this unit: gain (\d+) (coin|card)s?", desc_lower)
        amount = m.group(1)
        res = m.group(2)
        res_key = "coins" if res == "coin" else "cards"
        found_effects.append(f"eff_exhaust_gain_resource('self', '{res_key}', {amount})")
        
    if re.search(r"sacrifice a unit: gain (\d+) (coin|card)s?", desc_lower):
        m = re.search(r"sacrifice a unit: gain (\d+) (coin|card)s?", desc_lower)
        amount = m.group(1)
        res = m.group(2)
        res_key = "coins" if res == "coin" else "cards"
        found_effects.append(f"eff_sacrifice_gain_resource({amount}, '{res_key}')")

    if re.search(r"pay (\d+) life: draw (\d+) cards?", desc_lower):
        m = re.search(r"pay (\d+) life: draw (\d+) cards?", desc_lower)
        cost = m.group(1)
        draw = m.group(2)
        found_effects.append(f"eff_pay_life_draw({cost}, {draw})")

    # Special Mechanics
    if "become a defender" in desc_lower:
        found_effects.append("eff_become_defender()")
        desc_lower = desc_lower.replace("become a defender", "")
    
    if re.search(r"(attack again|second attack|additional attack|activate twice)", desc_lower):
        m = re.search(r"(attack again|second attack|additional attack|activate twice)", desc_lower)
        # Check if it's "Ally units can activate twice" - dealt with below, avoid double match
        if not ("ally" in desc_lower and "activate twice" in m.group(0)):
             found_effects.append("eff_extra_attack(1)")
             desc_lower = desc_lower.replace(m.group(0), "")

    if "activate twice" in desc_lower and "ally" in desc_lower:
        found_effects.append("eff_refresh_activation_all_allies()")
        desc_lower = desc_lower.replace("activate twice", "")

    # Sacrifice to Deploy
    if re.search(r"sacrifice (?:a|an) (.+?) to deploy", desc_lower):
        m = re.search(r"sacrifice (?:a|an) (.+?) to deploy", desc_lower)
        sub_str = m.group(1).lower()
        subtype = None
        cost_min = 0
        if "demon" in sub_str: subtype = "demon"
        if "cost" in sub_str:
            c = re.search(r"cost (\d+)\+", sub_str)
            if c: cost_min = int(c.group(1))
        
        subtype_arg = f"'{subtype}'" if subtype else "None"
        found_effects.append(f"eff_sacrifice_to_deploy(subtype={subtype_arg}, cost_min={cost_min})")
        desc_lower = desc_lower.replace(m.group(0), "")

    # Relic Effects
    if "equipped unit" in desc_lower:
        if re.search(r"has (fly|overrun|tenacity|dash)", desc_lower):
            m = re.search(r"has (fly|overrun|tenacity|dash)", desc_lower)
            p = m.group(1).upper()
            found_effects.append(f"eff_grant_passive_to_equipped(PassiveEffect.{p})")
            desc_lower = desc_lower.replace(m.group(0), "")
        
        if re.search(r"\+(\d+)/\+(\d+)", desc_lower):
            m = re.search(r"\+(\d+)/\+(\d+)", desc_lower)
            atk, def_val = m.group(1), m.group(2)
            found_effects.append(f"eff_grant_stats_to_equipped({atk}, {def_val})")
            desc_lower = desc_lower.replace(m.group(0), "")
            
    # Copy Effects
    if "copy it" in desc_lower:
        if "attack effect" in desc_lower:
             found_effects.append("eff_copy_activated_effect(TriggerType.ATTACK)")
        elif "enter effect" in desc_lower:
             found_effects.append("eff_copy_activated_effect(TriggerType.ENTER)")
        desc_lower = desc_lower.replace("copy it", "")

    # Resource Gain/Loss
    if re.search(r"gains? (\d+) coins?(?!\s+for each)", desc_lower):
        n = re.search(r"gains? (\d+) coins?", desc_lower).group(1)
        found_effects.append(f"eff_gain_coins({n})")
    
    if re.search(r"draws? (?:a )?cards? for every (\d+) coins? spent", desc_lower):
        per_coins = re.search(r"for every (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_draw_per_coins_spent(1, {per_coins})")

    if re.search(r"draws? (\d+)(?: cards?)?(?!\s+for each)", desc_lower):
        n = re.search(r"draws? (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_draw({n})")
    
    if re.search(r"draw until (\d+) cards?", desc_lower):
        n = re.search(r"draw until (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_draw_until({n})")
        
    if re.search(r"gains? (\d+) life(?!\s+for each)", desc_lower):
        n = re.search(r"gains? (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_heal_self({n})")
    
    if re.search(r"loses? (\d+) life(?!\s+for each)", desc_lower):
        n = re.search(r"loses? (\d+)", desc_lower).group(1)
        if "opponent" in desc_lower:
            found_effects.append(f"eff_damage_target({n})")
        else:
            found_effects.append(f"eff_damage_self({n})")
    
    if re.search(r"pay (\d+) life", desc_lower):
        n = re.search(r"pay (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_damage_self({n})")

    if re.search(r"deals? (\d+) damage for each unit", desc_lower):
        amount = re.search(r"deals? (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_damage_scaling({amount}, 1, 'all_units', 'enemy_unit')")

    # Damage
    if re.search(r"deals? (\d+) damage(?!\s+for each)", desc_lower):
        n = re.search(r"deals? (\d+)", desc_lower).group(1)
        if "opponent" in desc_lower or "player" in desc_lower:
            found_effects.append(f"eff_damage_target({n})")
        else:
            found_effects.append(f"eff_damage_target_unit({n})")

    # Tokens logic moved to top (lines 99+) to support complex matching


    # Status
    if "poison" in desc_lower and ("enemy" in desc_lower or "target" in desc_lower):
        target = 'enemy_unit'
        if "each enemy" in desc_lower: target = 'all_enemies'
        found_effects.append(f"eff_add_status_target(StatusEffect.POISONED, '{target}')")
        
    if "paralyze" in desc_lower and ("enemy" in desc_lower or "target" in desc_lower):
        target = 'enemy_unit'
        if "each enemy" in desc_lower: target = 'all_enemies'
        found_effects.append(f"eff_add_status_target(StatusEffect.PARALYZED, '{target}')")
        
    if "burn" in desc_lower and ("enemy" in desc_lower or "target" in desc_lower):
        found_effects.append("eff_add_status_target(StatusEffect.BURNED, 'enemy_unit')")
    
    # Buffs
    if re.search(r"gains? \+(\d+)/\+(\d+)", desc_lower):
        m = re.search(r"gains? \+(\d+)/\+(\d+)", desc_lower)
        atk, def_val = m.group(1), m.group(2)
        keywords_list = []
        if "fly" in desc_lower: keywords_list.append("PassiveEffect.FLY")
        if "overrun" in desc_lower: keywords_list.append("PassiveEffect.OVERRUN")
        if "tenacity" in desc_lower: keywords_list.append("PassiveEffect.TENACITY")
        if "dash" in desc_lower: keywords_list.append("PassiveEffect.DASH")
        
        keywords_code = "[" + ", ".join(keywords_list) + "]"
        
        target = "self"
        if "another unit" in desc_lower: target = "another"
        elif "each other ally unit" in desc_lower: target = "all_allies_except_self"
        elif "ally units" in desc_lower: target = "all_allies"
        elif "ally tokens" in desc_lower: target = "all_tokens"
        
        found_effects.append(f"eff_buff_target({atk}, {def_val}, {keywords_code}, target='{target}')")

    elif re.search(r"gains? \+(\d+) (?:atk|attack|power)", desc_lower):
        atk = re.search(r"gains? \+(\d+) (?:atk|attack|power)", desc_lower).group(1)
        def_val = 0
        keywords_list = []
        if "fly" in desc_lower: keywords_list.append("PassiveEffect.FLY")
        if "overrun" in desc_lower: keywords_list.append("PassiveEffect.OVERRUN")
        if "tenacity" in desc_lower: keywords_list.append("PassiveEffect.TENACITY")
        if "dash" in desc_lower: keywords_list.append("PassiveEffect.DASH")
        
        keywords_code = "[" + ", ".join(keywords_list) + "]"
        
        target = "self"
        if "another unit" in desc_lower: target = "another"
        elif "each other ally unit" in desc_lower: target = "all_allies_except_self"
        elif "ally units" in desc_lower: target = "all_allies"
        elif "ally tokens" in desc_lower: target = "all_tokens"
        
        found_effects.append(f"eff_buff_target({atk}, {def_val}, {keywords_code}, target='{target}')")

    # Keyword only buffs
    elif re.search(r"gains? (?:(overrun|tenacity|fly|dash)(?:, | and )?)+", desc_lower):
        keywords_list = []
        if "fly" in desc_lower: keywords_list.append("PassiveEffect.FLY")
        if "overrun" in desc_lower: keywords_list.append("PassiveEffect.OVERRUN")
        if "tenacity" in desc_lower: keywords_list.append("PassiveEffect.TENACITY")
        if "dash" in desc_lower: keywords_list.append("PassiveEffect.DASH")
        
        keywords_code = "[" + ", ".join(keywords_list) + "]"
        
        target = "self"
        if "another unit" in desc_lower: target = "another"
        elif "each other ally unit" in desc_lower: target = "all_allies_except_self"
        elif "ally units" in desc_lower: target = "all_allies"
        elif "ally tokens" in desc_lower: target = "all_tokens"
        
        found_effects.append(f"eff_buff_target(0, 0, {keywords_code}, target='{target}')")

        
    # Counters (Improved)
    if re.search(r"put (?:a |an |(\d+) )?(power|weak) counters? on ((?:(?! for each).)+)(?:$|\.| and| then|,)", desc_lower):
        m = re.search(r"put (?:a |an |(\d+) )?(power|weak) counters? on ((?:(?! for each).)+)(?:$|\.| and| then|,)", desc_lower)
        amount_str, c_type, target_str = m.group(1), m.group(2), m.group(3)
        amount = int(amount_str) if amount_str else 1
        
        target = "self"
        if "all allies" in target_str: target = "all_allies"
        elif "another" in target_str: target = "another"
        elif "each other ally" in target_str: target = "all_allies_except_self"
        elif "each ally" in target_str: target = "all_allies"
        elif "enemy" in target_str: target = "enemy"
        
        found_effects.append(f"eff_add_counter('{c_type}', {amount}, target='{target}')")

    # Reveal Relic
    if re.search(r"reveal (?:a |an )?(.+?) relic", desc_lower):
        m = re.search(r"reveal (?:a |an )?(.+?) relic", desc_lower)
        sub_str = m.group(1).strip()
        found_effects.append(f"eff_reveal_card_hand('{sub_str}')")

    # Sacrifice for coins
    if "sacrifice units for coins" in desc_lower:
        found_effects.append("eff_sacrifice_units_for_resource('coins', 1)")

    # Conditional Sacrifice Count
    if re.search(r"if (\d+)\+ sacrificed draw (\d+)", desc_lower):
        m = re.search(r"if (\d+)\+ sacrificed draw (\d+)", desc_lower)
        count, draw = m.group(1), m.group(2)
        found_effects.append(f"eff_if_sacrificed_count({count}, eff_draw({draw}))")
        
    # Protection
    if "while defending other ally units can't be attacked" in desc_lower:
        found_effects.append("eff_protect_allies_while_defending()")

    
    # Card Manipulation
    if re.search(r"deploy unit from graveyard and give it (.+)", desc_lower):
        m = re.search(r"deploy unit from graveyard and give it (.+)", desc_lower)
        passives_str = m.group(1)
        passives_list = []
        if "fly" in passives_str: passives_list.append("PassiveEffect.FLY")
        if "tenacity" in passives_str: passives_list.append("PassiveEffect.TENACITY")
        if "dash" in passives_str: passives_list.append("PassiveEffect.DASH")
        if "overrun" in passives_str: passives_list.append("PassiveEffect.OVERRUN")
        
        p_code = "[" + ", ".join(passives_list) + "]"
        found_effects.append(f"eff_deploy_graveyard_with_buffs(passives={p_code})")

    if re.search(r"play a (.+?) relic for free", desc_lower):
        m = re.search(r"play a (.+?) relic for free", desc_lower)
        sub_str = m.group(1).strip()
        found_effects.append(f"eff_play_from_hand_free(subtype_name='{sub_str}', card_type=CardType.RELIC)")
        
    if "play card for free" in desc_lower or "play a card for free" in desc_lower:
        found_effects.append("eff_play_from_hand_free()")

    if "reveal the top card and add it to hand" in desc_lower or "reveal the top card and add it to your hand" in desc_lower:
        found_effects.append("eff_reveal_top_and_add_to_hand(1)")
    if "send the top card of your deck to your reserve" in desc_lower:
        found_effects.append("eff_deck_to_reserve(1)")
        
    if "send a card from your reserve to the top of your deck" in desc_lower:
        found_effects.append("eff_reserve_to_top_deck(1)")

    if "send an enemy to the top of the deck" in desc_lower:
        found_effects.append("eff_send_enemy_top_deck()")

    if re.search(r"dig (\d+)", desc_lower):
        n = re.search(r"dig (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_mill({n})")
    
    if re.search(r"discards? (\d+) cards?", desc_lower):
        n = re.search(r"discards? (\d+)", desc_lower).group(1)
        if "opponent" in desc_lower:
            found_effects.append(f"eff_discard_target({n}, target='opponent', random_discard=True)")
        else:
            found_effects.append(f"eff_discard_target({n}, target='self')")
    
    if "discard a card" in desc_lower:
        if "opponent" in desc_lower:
            found_effects.append("eff_discard_target(1, target='opponent', random_discard=True)")
        else:
            found_effects.append("eff_discard_target(1, target='self')")
             
    if re.search(r"return .+? to (?:the )?hand", desc_lower):
        if "this unit" in desc_lower or "self" in desc_lower: # implicit self
            found_effects.append("eff_return_self_hand()")
        elif "opponent" in desc_lower or "enemy" in desc_lower:
            found_effects.append("eff_return_target_hand('enemy_unit')")
        elif "ally" in desc_lower:
            found_effects.append("eff_return_target_hand('ally_unit')")
            
    if re.search(r"discard (\d+) (?:card )?to draw (\d+)", desc_lower):
        m = re.search(r"discard (\d+) (?:card )?to draw (\d+)", desc_lower)
        d_count, draw_count = int(m.group(1)), int(m.group(2))
        found_effects.append(f"eff_discard_to_draw({d_count}, {draw_count})")
        
    if re.search(r"pay (x|\d+) coins? to draw (x|\d+) and gain (2x|\d+) life", desc_lower):
        # Specific case: "Pay X coins to draw X and gain 2X life"
        found_effects.append("eff_pay_x_coins_draw_x_gain_2x_life()")
        
    if re.search(r"look at top (\d+) (?:cards? )?add (\d+) to hand", desc_lower):
        m = re.search(r"look at top (\d+) (?:cards? )?add (\d+) to hand", desc_lower)
        look, add = int(m.group(1)), int(m.group(2))
        found_effects.append(f"eff_look_top_add_hand({look}, {add})")
        
    if re.search(r"sacrifice unit to deploy one with cost \+1", desc_lower):
        found_effects.append("eff_pod(cost_increase=1)")

    if re.search(r"reveal top (\d+) deploy up to (\d+) cost (\d+) or less", desc_lower):
        m = re.search(r"reveal top (\d+) deploy up to (\d+) cost (\d+) or less", desc_lower)
        look, deploy_count, cost_max = int(m.group(1)), int(m.group(2)), int(m.group(3))
        found_effects.append(f"eff_reveal_top_deploy({look}, {deploy_count}, {cost_max})")

    if re.search(r"erase top card of deck and you may play it for free", desc_lower):
        found_effects.append("eff_play_top_deck_free()")

    if re.search(r"make x/x wurm token. if x=(\d+)\+ deploy wurm from reserve", desc_lower):
        threshold = int(re.search(r"x=(\d+)", desc_lower).group(1))
        found_effects.append(f"eff_make_x_x_wurm_conditional_deploy({threshold})")
        
    if re.search(r"put x power counters on each ally then put x weak counters on each enemy", desc_lower):
        found_effects.append("eff_x_counters_all_x_life_swing()")

    if re.search(r"select (\d+) from reserve. opponent picks (\d+) to discard. add other (\d+) to hand", desc_lower):
        found_effects.append("eff_gifts_ungiven_reserve()")

            
    if re.search(r"deploy a (.+?) from (your )?graveyard", desc_lower):
        m = re.search(r"deploy a (.+?) from (your )?graveyard", desc_lower)
        sub_str = m.group(1).lower()
        sub_enum = "None"
        if "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        elif "demon" in sub_str: sub_enum = "CardSubtype.DEMON"
        elif "soldier" in sub_str: sub_enum = "CardSubtype.SOLDIER"
        
        # Check for dynamic damage
        if "lose life equal to its cost" in desc_lower:
            found_effects.append(f"eff_deploy_graveyard_pay_life({sub_enum})")
        else:
            found_effects.append(f"eff_deploy_from_graveyard(subtype={sub_enum})")
    
    if re.search(r"deploy a unit with cost (\d+) from your hand", desc_lower):
        n = re.search(r"cost (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_deploy_from_hand({n})")
        
    if re.search(r"(?:reveal|add) a (.+?) from (your )?reserve", desc_lower):
        m = re.search(r"(?:reveal|add) a (.+?) from (your )?reserve", desc_lower)
        sub_str = m.group(1).lower()
        sub_enum = "None"
        if "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        elif "bird" in sub_str: sub_enum = "CardSubtype.BIRD"
        elif "merchant" in sub_str: sub_enum = "CardSubtype.MERCHANT"
        elif "soldier" in sub_str: sub_enum = "CardSubtype.SOLDIER"
        elif "demon" in sub_str: sub_enum = "CardSubtype.DEMON"
        elif "beast" in sub_str: sub_enum = "CardSubtype.BEAST"
        
        cost_max = 100
        if "cost 1 or less" in desc_lower: cost_max = 1
        
        found_effects.append(f"eff_search_reserve_hand({sub_enum}, {cost_max})")

    # Deploy from Reserve
    if re.search(r"deploy a (?:cost (\d+) )?(.+?) from (your )?reserve", desc_lower):
        m = re.search(r"deploy a (?:cost (\d+) )?(.+?) from (your )?reserve", desc_lower)
        cost = m.group(1) if m.group(1) else "100"
        sub_str = m.group(2).lower()
        sub_enum = "None"
        if "demon" in sub_str: sub_enum = "CardSubtype.DEMON"
        
        found_effects.append(f"eff_deploy_from_reserve({cost}, {sub_enum})")

    # Erase from graveyard
    if re.search(r"erase (an?|another|the) (.+?) from (your )?graveyard", desc_lower):
        m = re.search(r"erase (an?|another|the) (.+?) from (your )?graveyard", desc_lower)
        sub_str = m.group(2).lower()
        sub_enum = "None"
        if "rat" in sub_str: sub_enum = "CardSubtype.RAT"
        
        count = 1
        if "2 cards" in desc_lower: count = 2
        
        found_effects.append(f"eff_erase_graveyard({count}, {sub_enum})")

    # Sacrifice
    if re.search(r"sacrifice (?:a|an) (?:(.+?) )?unit", desc_lower):
        m = re.search(r"sacrifice (?:a|an) (?:(.+?) )?unit", desc_lower)
        target = "self_choice"
        if m.group(1) and "another" in m.group(1):
            target = "another"
        elif "opponent" in desc_lower: # "opponent sacrifices a unit"
            target = "opponent_choice"
            found_effects.append(f"eff_force_sacrifice_target(target='opponent')")
        
        if target != "opponent_choice":
            found_effects.append(f"eff_sacrifice_unit(1, target='{target}')")

    # Destroy / Control / Deploy
    if re.search(r"destroy (?:target |an? |all )?(unit|enemy|ally|relic)s?", desc_lower):
        m = re.search(r"destroy (?:target |an? |all )?(unit|enemy|ally|relic)s?", desc_lower)
        t_type = m.group(1)
        target = 'enemy_unit'
        if t_type == 'ally': target = 'ally_unit'
        elif t_type == 'unit': target = 'any_unit'
        elif t_type == 'relic': target = 'target_relic'
        
        if "all" in m.group(0):
            if target == 'enemy_unit': target = 'all_enemies'
            elif target == 'ally_unit': target = 'all_allies'
            else: target = 'all_units'
            
        found_effects.append(f"eff_destroy_target('{target}')")

    if re.search(r"gain control (?:of|over) (?:target |an? )?(unit|enemy|ally)(?: cost (\d+) or less)?", desc_lower):
        m = re.search(r"gain control (?:of|over) (?:target |an? )?(unit|enemy|ally)(?: cost (\d+) or less)?", desc_lower)
        cost = int(m.group(2)) if m.group(2) else 100
        found_effects.append(f"eff_gain_control_target('enemy_unit', max_cost={cost})")
        
    if re.search(r"deploy (?:unit|an? unit) (?:cost (\d+) or less )?from (?:your )?graveyard", desc_lower):
        m = re.search(r"deploy (?:unit|an? unit) (?:cost (\d+) or less )?from (?:your )?graveyard", desc_lower)
        cost = int(m.group(1)) if m.group(1) else 100
        found_effects.append(f"eff_deploy_from_graveyard(cost_max={cost})")

    if re.search(r"opponent sacrifices? (\d+) units?", desc_lower):
        n = re.search(r"opponent sacrifices? (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_force_sacrifice({n})")


    if re.search(r"sacrifice (\d+) (.+?) for (\d+) coins", desc_lower):
        m = re.search(r"sacrifice (\d+) (.+?) for (\d+) coins", desc_lower)
        count, sub_str, amount = int(m.group(1)), m.group(2), int(m.group(3))
        sub_enum = "CardSubtype.PLANT" if "plant" in sub_str else "None"
        found_effects.append(f"eff_sacrifice_subtype_reward({sub_enum}, {count}, 'coins', {amount})")

    if re.search(r"sacrifice (\d+) (.+?) for (\d+) counters", desc_lower):
        m = re.search(r"sacrifice (\d+) (.+?) for (\d+) counters", desc_lower)
        count, sub_str, amount = int(m.group(1)), m.group(2), int(m.group(3))
        sub_enum = "CardSubtype.PLANT" if "plant" in sub_str else "None"
        found_effects.append(f"eff_sacrifice_subtype_reward({sub_enum}, {count}, 'counters', {amount})")

    if re.search(r"sacrifice (\d+) (.+?) for (\d+) life swing", desc_lower):
        m = re.search(r"sacrifice (\d+) (.+?) for (\d+) life swing", desc_lower)
        count, sub_str, amount = int(m.group(1)), m.group(2), int(m.group(3))
        sub_enum = "CardSubtype.PLANT" if "plant" in sub_str else "None"
        found_effects.append(f"eff_sacrifice_subtype_reward({sub_enum}, {count}, 'life_swing', {amount})")
        
    if re.search(r"sacrifice (\d+) (.+?) for (\d+) cards", desc_lower):
        m = re.search(r"sacrifice (\d+) (.+?) for (\d+) cards", desc_lower)
        count, sub_str, amount = int(m.group(1)), m.group(2), int(m.group(3))
        sub_enum = "CardSubtype.PLANT" if "plant" in sub_str else "None"
        found_effects.append(f"eff_sacrifice_subtype_reward({sub_enum}, {count}, 'draw', {amount})")

    if re.search(r"sacrifice (\d+) (.+?) to deploy from graveyard", desc_lower):
        m = re.search(r"sacrifice (\d+) (.+?) to deploy from graveyard", desc_lower)
        count, sub_str = int(m.group(1)), m.group(2)
        sub_enum = "CardSubtype.PLANT" if "plant" in sub_str else "None"
        found_effects.append(f"eff_sacrifice_subtype_reward({sub_enum}, {count}, 'deploy_graveyard', 1)")

    if re.search(r"opponent discard (\d+) sacrifice (\d+) lose (\d+)", desc_lower):
        m = re.search(r"opponent discard (\d+) sacrifice (\d+) lose (\d+)", desc_lower)
        d, s, l = int(m.group(1)), int(m.group(2)), int(m.group(3))
        found_effects.append(f"eff_opp_discard_sac_lose({d}, {s}, {l})")

    if re.search(r"erase all enemy units", desc_lower):
        found_effects.append("eff_erase_all_enemies()")

    if re.search(r"destroy all then deploy from each graveyard", desc_lower):
        found_effects.append("eff_wrath_and_reanimate()")

    if re.search(r"deploy from reserve \(option to pay extra for 2nd\)", desc_lower):
        found_effects.append("eff_deploy_reserve_pay_kicker()")

    if re.search(r"closure checks for low hand/units/attacks", desc_lower):
        found_effects.append("eff_closure_low_resources_reward()")

    if re.search(r"remove counters status each enemy life swing", desc_lower):
        found_effects.append("eff_cleanse_enemies_life_swing()")

    if re.search(r"paralyze,? burn or poison up to (\d+) enemies", desc_lower):
        count = re.search(r"up to (\d+)", desc_lower).group(1)
        found_effects.append(f"eff_status_multi_target({count}, [StatusEffect.PARALYZED, StatusEffect.BURNED, StatusEffect.POISONED])")

    if re.search(r"add (?:unit|card) from graveyard to hand", desc_lower):
        found_effects.append("eff_graveyard_to_hand('unit')")

    if re.search(r"put (\d+) counters on all and give (.+)", desc_lower):
        m = re.search(r"put (\d+) counters on all and give (.+)", desc_lower)
        count = int(m.group(1))
        kw_str = m.group(2)
        keywords = []
        if "fly" in kw_str: keywords.append("PassiveEffect.FLY")
        if "overrun" in kw_str: keywords.append("PassiveEffect.OVERRUN")
        if "tenacity" in kw_str: keywords.append("PassiveEffect.TENACITY")
        kw_list = "[" + ", ".join(keywords) + "]"
        found_effects.append(f"eff_buff_target({count}, {count}, {kw_list}, target='all_allies')")
        
    if re.search(r"put (\d+) power counters and give (.+)", desc_lower):
        m = re.search(r"put (\d+) power counters and give (.+)", desc_lower)
        count = int(m.group(1))
        kw_str = m.group(2)
        keywords = []
        if "fly" in kw_str: keywords.append("PassiveEffect.FLY")
        if "overrun" in kw_str: keywords.append("PassiveEffect.OVERRUN")
        if "tenacity" in kw_str: keywords.append("PassiveEffect.TENACITY")
        kw_list = "[" + ", ".join(keywords) + "]"
        found_effects.append(f"eff_buff_target({count}, {count}, {kw_list}, target='self')")

    if re.search(r"erase the top card of your deck", desc_lower):
        found_effects.append("eff_erase_top_deck(1)")

    if re.search(r"deploy this unit", desc_lower):
        found_effects.append("eff_deploy_self()")
        
    if re.search(r"look at the top card of (?:the|your) deck", desc_lower):
        found_effects.append("eff_scry_complex(1)")

    # Scry
    if "look at the top card" in desc_lower and "eff_scry_complex" not in str(found_effects):
        found_effects.append("eff_scry(1)")

    # Construct final factory call
    if not found_effects:
        safe_desc = description.replace("'", "\\'").replace('\n', '\\n').replace('\r', '')
        return f"eff_generic('{safe_desc}')"
    elif len(found_effects) == 1:
        return found_effects[0]
    else:
        # Deduplicate identical effects
        unique_effects = []
        for e in found_effects:
            if e not in unique_effects:
                unique_effects.append(e)
        
        if len(unique_effects) == 1:
            return unique_effects[0]
            
        list_str = "[" + ", ".join(unique_effects) + "]"
        return f"eff_composite({list_str})"

def map_text_to_effects(text: str) -> str:
    if not text or text.lower() == "none":
        return "[]"
        
    valid_triggers_list = ["Enter", "Death", "Attack", "Defend", "Loot", "Grudge", "Rush", "Survivor", "Closure", "Harvest", "Ability"]
    # Regex to find triggers. 
    trigger_pattern = r"(?:^|[\.\n]\s*)((?:" + "|".join(valid_triggers_list) + r")(?:/[a-zA-Z]+)*)\s*-\s*"
    
    import re
    matches = list(re.finditer(trigger_pattern, text, re.IGNORECASE))
    
    segments = []
    if not matches:
        segments.append((["TriggerType.NONE"], text))
    else:
        if matches[0].start() > 0:
            pre_text = text[:matches[0].start()].strip()
            if pre_text:
                segments.append((["TriggerType.NONE"], pre_text))
        
        for i, m in enumerate(matches):
            trigger_str = m.group(1)
            
            t_list = []
            for t_part in trigger_str.split("/"):
                t_clean = t_part.strip().upper()
                if t_clean in [t.upper() for t in valid_triggers_list]:
                    t_list.append(f"TriggerType.{t_clean}")
            
            if not t_list: t_list = ["TriggerType.NONE"]
            
            start = m.end()
            end = matches[i+1].start() if i+1 < len(matches) else len(text)
            desc = text[start:end].strip()
            if desc.endswith("."): desc = desc[:-1]
            
            segments.append((t_list, desc))
            
    effects_code = []
    for triggers, desc in segments:
        factory_call = parse_effect_behavior(desc)
        safe_desc = desc.replace("'", "\\'").replace('\n', '\\n').replace('\r', '')
        for t in triggers:
            effects_code.append(f"Effect(trigger={t}, behavior={factory_call}, description='{safe_desc}')")
            
    return "[" + ", ".join(effects_code) + "]"

def main():
    header = """from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple, Callable, Any
from enums import CardType, CardSubtype, Rarity, Phase, StatusEffect, TriggerType, PassiveEffect, ActionType, Zone
from actions import ChooseOptionAction, Action

# --- Core Classes ---

@dataclass
class Effect:
    trigger: TriggerType
    behavior: Callable
    description: str

    def resolve(self, game, source, controller, **kwargs):
        return self.behavior(game, source, controller, **kwargs)

@dataclass
class CardTemplate:
    name: str
    card_type: CardType
    subtype: CardSubtype
    cost: int
    rarity: Rarity
    base_attack: int
    base_defense: int
    passives: List[PassiveEffect] = field(default_factory=list)
    effects: List[Effect] = field(default_factory=list)
    is_token: bool = False
    is_unique: bool = False
    flavor_text: str = ""

    def instantiate(self):
        return CardInstance(
            name=self.name,
            card_type=self.card_type,
            subtype=self.subtype,
            cost=self.cost,
            base_attack=self.base_attack,
            base_defense=self.base_defense,
            passives=list(self.passives),
            effects=list(self.effects),
            is_token=self.is_token,
            is_unique=self.is_unique,
            template=self
        )

@dataclass
class CardInstance:
    name: str
    card_type: CardType
    subtype: CardSubtype
    cost: int
    base_attack: int
    base_defense: int
    passives: List[PassiveEffect]
    effects: List[Effect]
    is_token: bool
    is_unique: bool
    template: Optional[CardTemplate] = None
    id: str = field(default_factory=lambda: f"card_{random.randint(100000, 999999)}")
    is_defending: bool = False
    equipped_relics: List['CardInstance'] = field(default_factory=list)
    owner_index: int = -1
    
    # Dynamic state
    current_attack: int = 0
    current_defense: int = 0
    damage_taken: int = 0
    temp_def_reduction: int = 0
    status_effects: List[StatusEffect] = field(default_factory=list)
    counters: Dict[str, int] = field(default_factory=dict)
    
    def __post_init__(self):
        self.current_attack = self.base_attack
        self.current_defense = self.base_defense
        self.base_passives = list(self.passives) # Store base passives for reset
        self.activated_this_turn = False
        self.deployed_this_turn = False

    def reset_for_new_turn(self):
        self.current_attack = self.base_attack
        self.current_defense = self.base_defense
        self.passives = list(self.base_passives)
        self.activated_this_turn = False
        self.deployed_this_turn = False
        self.damage_taken = 0
        self.temp_def_reduction = 0
        self.is_defending = False


    def detach_relic(self, relic):
        if relic in self.equipped_relics:
            self.equipped_relics.remove(relic)

    @property
    def attack(self):
        return self.current_attack

    @property
    def defense(self):
        return self.current_defense

    @property
    def power_tokens(self):
        return self.counters.get("power", 0)

    @power_tokens.setter
    def power_tokens(self, value):
        self.counters["power"] = value

    @property
    def weak_tokens(self):
        return self.counters.get("weak", 0)

    @weak_tokens.setter
    def weak_tokens(self, value):
        self.counters["weak"] = value

    def is_paralyzed(self):
        return StatusEffect.PARALYZED in self.status_effects

    def is_poisoned(self):
        return StatusEffect.POISONED in self.status_effects

    def is_burned(self):
        return StatusEffect.BURNED in self.status_effects

    def has_passive(self, passive: PassiveEffect) -> bool:
        return passive in self.passives

    def can_attack(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        if self.deployed_this_turn and not self.has_passive(PassiveEffect.DASH): return False
        if self.current_attack <= 0: return False
        return True

    def can_defend(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        return True

    def can_activate(self) -> bool:
        if self.is_paralyzed(): return False
        if self.activated_this_turn: return False
        if self.deployed_this_turn and not self.has_passive(PassiveEffect.DASH): return False
        return True

# --- Effect Factories ---

def eff_composite(effects_list):
    def fn(game, source, controller, **kwargs):
        for eff in effects_list:
            eff(game, source, controller, **kwargs)
    return fn

def eff_pay_life_draw(life_cost: int, draw_count: int):
    def fn(game, source, controller, **kwargs):
        if controller.life_points > life_cost:
            controller.life_points -= life_cost
            controller.life_lost_this_turn += life_cost
            for _ in range(draw_count):
                controller.draw()
            game.log("PAY_LIFE_DRAW", {"player": controller.name, "cost": life_cost, "draw": draw_count})
    return fn

def eff_exhaust_target(target_type: str = "another"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "another":
            targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        
        if targets:
            # Exhaust logic: set activated_this_turn = True?
            # Or is there an Exhaust state?
            # Game engine checks activated_this_turn for abilities/attacks.
            # But "Exhaust" usually means "tap".
            t = random.choice(targets)
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})
            return True # Success
        return False
    return fn

def eff_exhaust_gain_resource(target_type: str, resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        # Find target to exhaust
        targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("EXHAUST_GAIN", {"card": t.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_gain_resource(amount: int, resource: str):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if candidates:
            u = random.choice(candidates)
            controller.field_units.remove(u)
            controller.graveyard.append(u)
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})
    return fn

def eff_static_debuff_enemies(atk_penalty, def_penalty):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        for u in opponent.field_units:
             # This is a one-shot application, intended for Start Turn / Enter triggers
             u.current_attack = max(0, u.current_attack - atk_penalty)
             u.current_defense = max(0, u.current_defense - def_penalty)
        game.log("DEBUFF_ENEMIES", {"atk": atk_penalty, "def": def_penalty})
    return fn

def eff_while_control_buff_self(subtype_str, atk, def_val):
    def fn(game, source, controller, **kwargs):
        # Check condition
        has_subtype = any(u.subtype.value == subtype_str and u != source for u in controller.field_units)
        if has_subtype:
            source.current_attack += atk
            source.current_defense += def_val
            game.log("CONDITIONAL_BUFF", {"card": source.name})
    return fn

def eff_become_defender():
    def fn(game, source, controller, **kwargs):
        source.is_defending = True
        game.log("BECOME_DEFENDER", {"card": source.name})
    return fn

def eff_extra_attack(count: int = 1):
    def fn(game, source, controller, **kwargs):
        source.activated_this_turn = False
        game.log("EXTRA_ATTACK", {"card": source.name, "count": count})
    return fn

def eff_sacrifice_to_deploy(subtype: str = None, cost_min: int = 0):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if subtype:
            candidates = [u for u in candidates if u.subtype.name == subtype]
        if cost_min > 0:
            candidates = [u for u in candidates if u.cost >= cost_min]
        
        if candidates:
            sac = candidates[0]
            if sac in controller.field_units:
                controller.field_units.remove(sac)
                controller.graveyard.append(sac)
                game.log("SACRIFICE_TO_DEPLOY", {"sacrificed": sac.name, "deployed": source.name})
    return fn

def eff_grant_passive_to_equipped(passive_enum):
    def fn(game, source, controller, **kwargs):
        target_unit = None
        for u in controller.field_units:
            if source in u.equipped_relics:
                target_unit = u
                break
        
        if target_unit and passive_enum not in target_unit.passives:
            target_unit.passives.append(passive_enum)
            game.log("GRANT_PASSIVE", {"relic": source.name, "unit": target_unit.name, "passive": passive_enum.name})
    return fn

def eff_grant_stats_to_equipped(atk: int, def_val: int):
    def fn(game, source, controller, **kwargs):
        target_unit = None
        for u in controller.field_units:
            if source in u.equipped_relics:
                target_unit = u
                break
        
        if target_unit:
            target_unit.current_attack += atk
            target_unit.current_defense += def_val
            game.log("GRANT_STATS", {"relic": source.name, "unit": target_unit.name, "atk": atk, "def": def_val})
    return fn

def eff_copy_activated_effect(trigger_type):
    def fn(game, source, controller, **kwargs):
        game.log("COPY_EFFECT", {"source": source.name, "trigger": trigger_type.name})
    return fn

def eff_refresh_activation_all_allies():
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            u.activated_this_turn = False
        game.log("REFRESH_ALLIES", {"source": source.name})
    return fn

def eff_reveal_card_hand(subtype_name: str):
    def fn(game, source, controller, **kwargs):
        game.log("REVEAL_HAND", {"player": controller.name, "subtype": subtype_name})
    return fn

def eff_sacrifice_units_for_resource(resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.cost <= 1 and not u.is_unique]
        count = 0
        for u in list(candidates):
            if u in controller.field_units:
                controller.field_units.remove(u)
                controller.graveyard.append(u)
                count += 1
                controller.units_sacrificed_this_turn += 1
        
        if resource == "coins":
            controller.coins += count * amount
        game.log("SACRIFICE_MANY", {"count": count, "resource": resource})
    return fn

def eff_if_sacrificed_count(min_count: int, effect_true):
    def fn(game, source, controller, **kwargs):
        if controller.units_sacrificed_this_turn >= min_count:
            effect_true(game, source, controller, **kwargs)
    return fn

def eff_deploy_graveyard_with_buffs(passives, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
            
        if candidates:
            card = random.choice(candidates)
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            for p in passives:
                if p not in card.passives:
                    card.passives.append(p)
            game.log("DEPLOY_GRAVEYARD_BUFF", {"card": card.name, "passives": [p.name for p in passives]})
    return fn

def eff_play_from_hand_free(subtype_name=None, card_type=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.hand]
        if card_type:
            candidates = [c for c in candidates if c.card_type == card_type]
        if subtype_name:
            candidates = [c for c in candidates if subtype_name.lower() in c.subtype.value.lower() or subtype_name.lower() in c.name.lower()]
            
        if candidates:
            card = random.choice(candidates)
            if card.card_type == CardType.UNIT:
                controller.hand.remove(card)
                controller.field_units.append(card)
                game.log("PLAY_FREE", {"card": card.name})
            elif card.card_type == CardType.RELIC:
                controller.hand.remove(card)
                controller.field_relics.append(card)
                game.log("PLAY_FREE", {"card": card.name})
    return fn

def eff_protect_allies_while_defending():
    def fn(game, source, controller, **kwargs):
        game.log("PROTECT_ALLIES", {"source": source.name})
    return fn

def eff_force_sacrifice(count: int):
    def fn(game, source, controller, **kwargs):
        opponent = controller.opponent
        candidates = sorted(opponent.field_units, key=lambda u: u.cost)
        sacrificed = 0
        for u in candidates:
            if sacrificed >= count: break
            if u in opponent.field_units:
                opponent.field_units.remove(u)
                opponent.graveyard.append(u)
                sacrificed += 1
        game.log("FORCE_SACRIFICE", {"player": opponent.name, "count": sacrificed})
    return fn

def eff_return_target_hand(target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "enemy_unit":
            targets = game.players[1 - controller.index].field_units
        elif target_type == "ally_unit":
            targets = [u for u in controller.field_units if u != source]
            
        if targets:
            t = random.choice(targets)
            if t in game.players[1 - controller.index].field_units:
                game.players[1 - controller.index].field_units.remove(t)
                game.players[1 - controller.index].hand.append(t)
            elif t in controller.field_units:
                controller.field_units.remove(t)
                controller.hand.append(t)
            game.log("RETURN_HAND", {"card": t.name})
    return fn

def eff_discard_to_draw(discard_count=1, draw_count=1):
    def fn(game, source, controller, **kwargs):
        if len(controller.hand) >= discard_count:
            to_discard = random.sample(controller.hand, discard_count)
            for c in to_discard:
                controller.hand.remove(c)
                controller.graveyard.append(c)
            
            for _ in range(draw_count):
                if controller.deck:
                    controller.hand.append(controller.deck.pop(0))
            game.log("DISCARD_DRAW", {"discard": discard_count, "draw": draw_count})
    return fn

def eff_pay_x_coins_draw_x_gain_2x_life():
    def fn(game, source, controller, **kwargs):
        x = controller.coins
        if x > 0:
            controller.coins = 0
            drawn = 0
            for _ in range(x):
                if controller.deck:
                    controller.hand.append(controller.deck.pop(0))
                    drawn += 1
            gain = 2 * x
            controller.life_points += gain
            game.log("PAY_X_COINS", {"x": x, "drawn": drawn, "life_gain": gain})
    return fn

def eff_look_top_add_hand(look=1, add=1):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), look)
        top_cards = controller.deck[:available]
        
        # Simple AI: Pick random 'add' cards
        to_add = random.sample(top_cards, min(len(top_cards), add))
        for c in to_add:
            controller.deck.remove(c)
            controller.hand.append(c)
        
        # Put rest back (random order or bottom - usually bottom in TCGs, but here we keep simple)
        # Let's say shuffle rest back or put on bottom. "Look at top 4" usually implies order matters or rest goes bottom.
        # Assuming rest goes to bottom for now.
        rest = [c for c in top_cards if c not in to_add]
        for c in rest:
            controller.deck.remove(c)
            controller.deck.append(c)
            
        game.log("LOOK_ADD", {"look": look, "add": add, "added": [c.name for c in to_add]})
    return fn

def eff_pod(cost_increase=1):
    def fn(game, source, controller, **kwargs):
        # Sacrifice self or another unit? Usually requires sacrificing a unit.
        # "Sacrifice unit to deploy..."
        candidates = controller.field_units
        if not candidates: return
        
        sac = random.choice(candidates)
        cost = sac.cost
        
        controller.field_units.remove(sac)
        controller.graveyard.append(sac)
        
        target_cost = cost + cost_increase
        # Search deck (usually deck, sometimes reserve? "deploy one...". Assuming deck/reserve depending on text, but standard is deck)
        # If text says "deploy from reserve", we'd use that. "deploy one" usually implies deck or hand or reserve.
        # Let's assume Reserve for "Pod" style effects if not specified, or Deck.
        # Given "Birthing Pod" fetches from library (Deck).
        # But this game has a Reserve.
        # Let's search Deck first.
        targets = [c for c in controller.deck if c.card_type == CardType.UNIT and c.cost == target_cost]
        if not targets:
            targets = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost == target_cost]
            
        if targets:
            deploy = random.choice(targets)
            if deploy in controller.deck: controller.deck.remove(deploy)
            elif deploy in controller.reserve: controller.reserve.remove(deploy)
            
            controller.field_units.append(deploy)
            game.log("POD_EFFECT", {"sacrificed": sac.name, "deployed": deploy.name})
    return fn

def eff_reveal_top_deploy(look=1, deploy_count=1, cost_max=100):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), look)
        top_cards = controller.deck[:available]
        
        valid_targets = [c for c in top_cards if c.card_type == CardType.UNIT and c.cost <= cost_max]
        deployed = []
        
        if valid_targets:
            to_deploy = random.sample(valid_targets, min(len(valid_targets), deploy_count))
            for c in to_deploy:
                controller.deck.remove(c)
                controller.field_units.append(c)
                deployed.append(c)
                
        # Shuffle remaining back? Or discard? "reveal X ... deploy ... discard the rest"
        # Text says "discard the rest".
        remaining = [c for c in top_cards if c not in deployed]
        for c in remaining:
            if c in controller.deck: controller.deck.remove(c)
            controller.graveyard.append(c)
            
        game.log("REVEAL_DEPLOY", {"looked": look, "deployed": [c.name for c in deployed]})
    return fn

def eff_play_top_deck_free():
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        card = controller.deck[0]
        # "Erase top card ... play it for free"
        # Erase usually means remove from game (Exile). But here "play it".
        # So we move it from deck to stack/field.
        controller.deck.remove(card)
        
        if card.card_type == CardType.UNIT:
            controller.field_units.append(card)
        elif card.card_type == CardType.RELIC:
            controller.field_relics.append(card)
        game.log("PLAY_TOP_FREE", {"card": card.name})
    return fn

def eff_make_x_x_wurm_conditional_deploy(threshold=10):
    def fn(game, source, controller, **kwargs):
        # X is usually a variable. Here likely referencing some game state or mana?
        # "Make X/X Wurm token" usually implies X is defined elsewhere or is based on mana/lands.
        # But here X is seemingly unassigned.
        # Wait, if this is "X cost" card, X is cost.
        # But this is an effect.
        # Maybe X is the amount of coins spent? Or just a huge token?
        # Actually, maybe it depends on "X" in the cost of the card itself if it was a spell?
        # But these are Unit effects usually.
        # If it's a unit ability "Make X/X...", maybe X is mana paid?
        # Let's assume X = Coins for now, or X = Turn number?
        # Let's use Coins as X.
        x = controller.coins
        
        # Make X/X Token
        token = CardInstance(
            name=f"{x}/{x} Wurm Token",
            card_type=CardType.UNIT,
            subtype=CardSubtype.WURM,
            cost=0,
            base_attack=x,
            base_defense=x,
            passives=[],
            effects=[],
            is_token=True,
            is_unique=False
        )
        controller.field_units.append(token)
        
        if x >= threshold:
            # Deploy Wurm from reserve
            wurms = [c for c in controller.reserve if c.subtype == CardSubtype.WURM]
            if wurms:
                w = random.choice(wurms)
                controller.reserve.remove(w)
                controller.field_units.append(w)
        
        game.log("MAKE_X_WURM", {"x": x})
    return fn

def eff_x_counters_all_x_life_swing():
    def fn(game, source, controller, **kwargs):
        # "Put X power counters on each ally then put X weak counters on each enemy. Gain X life, opponent loses X life."
        # What is X?
        # Likely Coins again? Or maybe it's a variable cost ability?
        # If it's a card text "Pay X coins...", we handled that.
        # If it's just "Put X...", X must be defined.
        # Maybe X is the number of units?
        # Let's assume X = Coins for now as it's the main resource.
        x = controller.coins
        
        # Allies
        for u in controller.field_units:
            u.counters['power'] = u.counters.get('power', 0) + x
            
        # Enemies
        opponent = game.players[1 - controller.index]
        for u in opponent.field_units:
            u.counters['weak'] = u.counters.get('weak', 0) + x
            
        controller.life_points += x
        opponent.life_points -= x
        
        game.log("X_COUNTERS_SWING", {"x": x})
    return fn

def eff_gifts_ungiven_reserve():
    def fn(game, source, controller, **kwargs):
        # "Select 3 from reserve. Opponent picks 1 to discard. Add other 2 to hand."
        if len(controller.reserve) < 3: return
        
        candidates = random.sample(controller.reserve, 3)
        # Opponent picks 1 to discard (Random for AI)
        to_discard = random.choice(candidates)
        
        candidates.remove(to_discard)
        # Discard the one (move to graveyard?) - Reserve usually doesn't go to graveyard easily, but "discard" implies graveyard.
        if to_discard in controller.reserve:
            controller.reserve.remove(to_discard)
            controller.graveyard.append(to_discard)
            
        for c in candidates:
            if c in controller.reserve:
                controller.reserve.remove(c)
                controller.hand.append(c)
                
        game.log("GIFTS_RESERVE", {"discarded": to_discard.name, "added": [c.name for c in candidates]})
    return fn

def eff_sacrifice_subtype_reward(subtype, count, reward_type, amount):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u.subtype == subtype]
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
            
            # Reward
            if reward_type == 'coins':
                controller.coins += amount
            elif reward_type == 'counters':
                # Assume on self if source on field, else random ally?
                # Usually source is the one with the effect.
                if source in controller.field_units:
                    source.counters['power'] = source.counters.get('power', 0) + amount
                else:
                    # Fallback to random ally
                    if controller.field_units:
                        t = random.choice(controller.field_units)
                        t.counters['power'] = t.counters.get('power', 0) + amount
            elif reward_type == 'life_swing':
                controller.life_points += amount
                game.players[1 - controller.index].life_points -= amount
            elif reward_type == 'draw':
                for _ in range(amount):
                    if controller.deck: controller.hand.append(controller.deck.pop(0))
            elif reward_type == 'deploy_graveyard':
                # Deploy 'amount' units from graveyard (amount usually 1)
                eff_deploy_from_graveyard()(game, source, controller, **kwargs)
                
            game.log("SACRIFICE_REWARD", {"subtype": subtype.name, "count": count, "reward": reward_type})
    return fn

def eff_opp_discard_sac_lose(d_count=1, s_count=1, l_count=1):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        
        # Discard
        if len(opponent.hand) > 0:
            actual_d = min(len(opponent.hand), d_count)
            discards = random.sample(opponent.hand, actual_d)
            for c in discards:
                opponent.hand.remove(c)
                opponent.graveyard.append(c)
                
        # Sacrifice
        eff_force_sacrifice(s_count)(game, source, controller, **kwargs)
        
        # Lose Life
        opponent.life_points -= l_count
        
        game.log("OPP_DISCARD_SAC_LOSE", {"discard": d_count, "sac": s_count, "lose": l_count})
    return fn

def eff_erase_all_enemies():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        # Erase usually means exile (remove from game). 
        # Here we'll just remove them from field (and maybe not graveyard? "Erase" usually implies gone forever)
        # But for simplicity, let's just clear the field.
        # If "Erase" means Exile, we shouldn't put in graveyard.
        # Let's assume removed from game.
        count = len(opponent.field_units)
        opponent.field_units.clear()
        game.log("ERASE_ALL_ENEMIES", {"count": count})
    return fn

def eff_wrath_and_reanimate():
    def fn(game, source, controller, **kwargs):
        # Destroy all units
        all_units = controller.field_units + game.players[1 - controller.index].field_units
        for u in all_units:
            if u in controller.field_units:
                controller.field_units.remove(u)
                controller.graveyard.append(u)
            elif u in game.players[1 - controller.index].field_units:
                game.players[1 - controller.index].field_units.remove(u)
                game.players[1 - controller.index].graveyard.append(u)
        
        # Deploy from each graveyard
        eff_deploy_from_graveyard()(game, source, controller, **kwargs)
        # Opponent reanimate? "from each graveyard". Usually means each player deploys one.
        # We need to trigger opponent deploy too.
        opponent = game.players[1 - controller.index]
        opp_cands = [c for c in opponent.graveyard if c.card_type == CardType.UNIT]
        if opp_cands:
            c = random.choice(opp_cands)
            opponent.graveyard.remove(c)
            opponent.field_units.append(c)
            
        game.log("WRATH_REANIMATE", {})
    return fn

def eff_deploy_reserve_pay_kicker():
    def fn(game, source, controller, **kwargs):
        # Deploy from reserve
        cands = [c for c in controller.reserve if c.card_type == CardType.UNIT]
        if cands:
            c = random.choice(cands)
            controller.reserve.remove(c)
            controller.field_units.append(c)
            
            # Option to pay extra for 2nd (Kicker)
            # Simple AI: if have enough coins, pay it.
            # Assuming cost is like 3 coins? Or "pay extra" implies specific cost.
            # Let's assume cost is c.cost.
            if controller.coins >= c.cost and cands:
                # Find another
                c2 = random.choice([x for x in controller.reserve if x != c and x.card_type == CardType.UNIT])
                if c2:
                    controller.coins -= c.cost # Pay cost
                    controller.reserve.remove(c2)
                    controller.field_units.append(c2)
                    game.log("DEPLOY_RESERVE_KICKER", {"first": c.name, "second": c2.name})
            else:
                game.log("DEPLOY_RESERVE", {"card": c.name})
    return fn

def eff_closure_low_resources_reward():
    def fn(game, source, controller, **kwargs):
        # "Closure checks for low hand/units/attacks to give draw/angel/counters."
        # Low Hand (<2?) -> Draw 1
        if len(controller.hand) < 2:
            if controller.deck: controller.hand.append(controller.deck.pop(0))
            
        # Low Units (<2?) -> Make Angel (Guardian Angel?) or Counter
        if len(controller.field_units) < 2:
             eff_make_token('Guardian Angel', CardSubtype.ANGEL, 4, 4, [PassiveEffect.FLY])(game, source, controller, **kwargs)
        
        # Low Attacks? (Hard to track without state)
        # Assuming just the above two.
        game.log("CLOSURE_REWARD", {})
    return fn

def eff_cleanse_enemies_life_swing():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        count = 0
        for u in opponent.field_units:
            # Remove counters
            u.counters.clear()
            # Remove status
            u.status_effects.clear()
            count += 1
            
        if count > 0:
            controller.life_points += count
            opponent.life_points -= count
        game.log("CLEANSE_SWING", {"count": count})
    return fn

def eff_status_multi_target(count=1, statuses=None):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        targets = opponent.field_units
        if not targets: return
        
        # Pick up to 'count' targets
        actual_count = min(len(targets), count)
        chosen = random.sample(targets, actual_count)
        
        opts = statuses or [StatusEffect.POISONED] # Default
        
        for u in chosen:
            s = random.choice(opts)
            if s not in u.status_effects:
                u.status_effects.append(s)
            game.log("STATUS_MULTI", {"card": u.name, "status": s.name})
    return fn

def eff_graveyard_to_hand(target_type="unit"):
    def fn(game, source, controller, **kwargs):
        cands = [c for c in controller.graveyard]
        if target_type == "unit":
            cands = [c for c in cands if c.card_type == CardType.UNIT]
            
        if cands:
            c = random.choice(cands)
            controller.graveyard.remove(c)
            controller.hand.append(c)
            game.log("GRAVEYARD_TO_HAND", {"card": c.name})
    return fn

def eff_make_tokens_conditional(token_name, subtype, atk, def_val, passives, count_normal, count_cond, condition_type):
    def fn(game, source, controller, **kwargs):
        # Placeholder condition check - default to normal count
        count = count_normal
        if condition_type == 'not_hired':
            # Logic for "if not hired" (e.g. if cost paid == 0)
            pass 
        
        for _ in range(count):
            eff_make_token(token_name, subtype, atk, def_val, passives)(game, source, controller, **kwargs)
    return fn

def eff_add_counters_conditional(count_normal, count_cond, condition_type):
    def fn(game, source, controller, **kwargs):
        count = count_normal
        eff_add_counter('power', count, target='self')(game, source, controller, **kwargs)
    return fn

def eff_check_unit_count_action(action_type):
    def fn(game, source, controller, **kwargs):
        n = len(controller.field_units)
        if n >= 10 and 'win' in action_type:
            game.winner = controller.index
            game.log("WIN_CONDITION_MET", {"reason": "unit_count_10"})
        elif n >= 5 and 'destroy' in action_type:
            eff_destroy_target('enemy_unit')(game, source, controller, **kwargs)
        elif n >= 3 and 'draw' in action_type:
             eff_draw(1)(game, source, controller, **kwargs)
    return fn

def eff_search_top_deck(n, criteria):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        available = min(len(controller.deck), n)
        top = controller.deck[:available]
        candidates = []
        for c in top:
            if criteria == 'attack_effect' and any(e.trigger == TriggerType.ATTACK for e in c.effects):
                candidates.append(c)
            elif criteria == 'enter_effect' and any(e.trigger == TriggerType.ENTER for e in c.effects):
                candidates.append(c)
        
        if candidates:
            chosen = random.choice(candidates)
            if chosen in controller.deck:
                controller.deck.remove(chosen)
                controller.hand.append(chosen)
            game.log("SEARCH_TOP_DECK", {"criteria": criteria, "found": chosen.name})
            random.shuffle(controller.deck)
    return fn

def eff_graveyard_to_deck_bottom():
    def fn(game, source, controller, **kwargs):
        if controller.graveyard:
            c = random.choice(controller.graveyard)
            controller.graveyard.remove(c)
            controller.deck.append(c)
            game.log("GRAVEYARD_TO_BOTTOM", {"card": c.name})
    return fn

def eff_opp_discard_lose(n_discard, n_life):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - controller.index]
        if opp.hand:
            actual = min(len(opp.hand), n_discard)
            discards = random.sample(opp.hand, actual)
            for c in discards:
                opp.hand.remove(c)
                opp.graveyard.append(c)
        opp.life_points -= n_life
        game.log("OPP_DISCARD_LOSE", {"discard": n_discard, "lose": n_life})
    return fn

def eff_opp_sacrifice_lose(n_sac, n_life):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - controller.index]
        eff_force_sacrifice(n_sac)(game, source, controller, **kwargs)
        opp.life_points -= n_life
        game.log("OPP_SACRIFICE_LOSE", {"sac": n_sac, "lose": n_life})
    return fn

def eff_each_player_discard(n):
    def fn(game, source, controller, **kwargs):
        for p in game.players:
            if p.hand:
                actual = min(len(p.hand), n)
                discards = random.sample(p.hand, actual)
                for c in discards:
                    p.hand.remove(c)
                    p.graveyard.append(c)
        game.log("EACH_PLAYER_DISCARD", {"count": n})
    return fn

def eff_status_all_enemies(status):
    def fn(game, source, controller, **kwargs):
        opp = game.players[1 - controller.index]
        for u in opp.field_units:
            if status not in u.status_effects:
                u.status_effects.append(status)
        game.log("STATUS_ALL_ENEMIES", {"status": status.name})
    return fn

def eff_gain_resource_per_enemy_destroyed(resource):
    def fn(game, source, controller, **kwargs):
        count = 0 # Placeholder for turn_stats
        if resource == 'coins':
            controller.coins += count
        game.log("GAIN_RESOURCE_PER_DESTROYED", {"count": count})
    return fn

def eff_deploy_from_hand_free():
    def fn(game, source, controller, **kwargs):
        units = [c for c in controller.hand if c.card_type == CardType.UNIT]
        if units:
            c = random.choice(units)
            controller.hand.remove(c)
            controller.field_units.append(c)
            game.log("DEPLOY_HAND_FREE", {"card": c.name})
    return fn

def eff_sacrifice_to_deploy_reserve():
    def fn(game, source, controller, **kwargs):
        if controller.field_units:
            sac = random.choice(controller.field_units)
            controller.field_units.remove(sac)
            controller.graveyard.append(sac)
            res_units = [c for c in controller.reserve if c.card_type == CardType.UNIT]
            if res_units:
                d = random.choice(res_units)
                controller.reserve.remove(d)
                controller.field_units.append(d)
                game.log("SAC_DEPLOY_RESERVE", {"sac": sac.name, "deploy": d.name})
    return fn

def eff_reveal_deploy_cost_x():
    def fn(game, source, controller, **kwargs):
        x = source.cost
        if controller.deck:
            available = min(len(controller.deck), x)
            top = controller.deck[:available]
            deployed = []
            for c in top:
                controller.deck.remove(c)
                if c.card_type == CardType.UNIT and c.cost <= x:
                    controller.field_units.append(c)
                    deployed.append(c)
                else:
                    controller.graveyard.append(c)
            game.log("REVEAL_X_DEPLOY", {"x": x, "deployed": [c.name for c in deployed]})
    return fn

def eff_if_attack_count(min_count, effect):
    def fn(game, source, controller, **kwargs):
        attacks = game.turn_stats.get('attacks', 0)
        if attacks >= min_count:
             effect(game, source, controller, **kwargs)
    return fn

def eff_reserve_to_hand(count):
    def fn(game, source, controller, **kwargs):
        if controller.reserve:
            cands = random.sample(controller.reserve, min(len(controller.reserve), count))
            for c in cands:
                controller.reserve.remove(c)
                controller.hand.append(c)
            game.log("RESERVE_TO_HAND", {"cards": [c.name for c in cands]})
    return fn

def eff_generic(desc: str):
    def fn(game, source, controller, **kwargs):
        game.log("GENERIC_EFFECT", {"description": desc, "source": source.name})
    return fn

def eff_repeat(n: int, factory_fn):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            factory_fn(game, source, controller, **kwargs)
    return fn

def eff_draw(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            controller.draw()
            game.log("DRAW", {"player": controller.name, "amount": 1})
    return fn

def eff_draw_until(n: int):
    def fn(game, source, controller, **kwargs):
        while len(controller.hand) < n:
            if not controller.deck: break
            controller.draw()
        game.log("DRAW_UNTIL", {"player": controller.name, "target": n})
    return fn

def eff_gain_coins(n: int):
    def fn(game, source, controller, **kwargs):
        controller.coins += n
        game.log("GAIN_COINS", {"player": controller.name, "amount": n})
    return fn

def eff_mill(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.graveyard.append(card)
                game.log("MILL", {"player": controller.name, "card": card.name})
    return fn

def eff_discard_target(n: int = 1, target: str = "self", random_discard: bool = False):
    def fn(game, source, controller, **kwargs):
        players = []
        if target == "self":
            players = [controller]
        elif target == "opponent":
            players = [game.players[1 - controller.index]]
        elif target == "both":
            players = game.players
        
        for p in players:
            if not p.hand: continue
            is_random = random_discard or (p.index != controller.index)
            
            if is_random:
                count = min(len(p.hand), n)
                to_discard = random.sample(p.hand, count)
                for card in to_discard:
                    p.hand.remove(card)
                    p.graveyard.append(card)
                    game.log("DISCARD", {"player": p.name, "card": card.name, "random": True})
            else:
                count = min(len(p.hand), n)
                to_discard = random.sample(p.hand, count) # Simplified to random for now
                for card in to_discard:
                    p.hand.remove(card)
                    p.graveyard.append(card)
                    game.log("DISCARD", {"player": p.name, "card": card.name, "random": True})
    return fn

def eff_damage_target(amount: int):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        opponent.life_points -= amount
        opponent.life_lost_this_turn += amount
        game.log("DAMAGE", {"player": opponent.name, "amount": amount, "source": source.name})
    return fn

def eff_damage_target_unit(amount: int):
    def fn(game, source, controller, **kwargs):
        # Simplify: Random enemy unit
        opponent = game.players[1 - controller.index]
        if opponent.field_units:
            target = random.choice(opponent.field_units)
            target.damage_taken += amount
            game.log("DAMAGE_UNIT", {"target": target.name, "amount": amount})
    return fn

def eff_damage_self(amount: int):
    def fn(game, source, controller, **kwargs):
        controller.life_points -= amount
        controller.life_lost_this_turn += amount
        game.log("DAMAGE", {"player": controller.name, "amount": amount})
    return fn

def eff_damage_all_players(amount: int):
    def fn(game, source, controller, **kwargs):
        for p in game.players:
            p.life_points -= amount
            p.life_lost_this_turn += amount
            game.log("DAMAGE", {"player": p.name, "amount": amount})
    return fn

def eff_reserve_to_top_deck(count: int = 1):
    def fn(game, source, controller, **kwargs):
        for _ in range(count):
            if controller.reserve:
                # Random choice for simplicity as user interaction is complex
                card = random.choice(controller.reserve)
                controller.reserve.remove(card)
                controller.deck.insert(0, card)
                game.log("RESERVE_TO_TOP", {"player": controller.name, "card": card.name})
    return fn

def eff_send_enemy_top_deck():
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        if opponent.field_units:
            target = random.choice(opponent.field_units)
            opponent.field_units.remove(target)
            # If it's a token, it vanishes (standard TCG rule), but here we might just not put it in deck
            if not target.is_token:
                opponent.deck.insert(0, target)
                game.log("BOUNCE_TOP", {"target": target.name})
            else:
                game.log("BOUNCE_TOKEN_DESTROY", {"target": target.name})
    return fn

def eff_heal_self(amount: int):
    def fn(game, source, controller, **kwargs):
        controller.life_points += amount
        game.log("HEAL", {"player": controller.name, "amount": amount})
    return fn
    
def eff_make_token(name, subtype, atk, def_val, passives=None):
    def fn(game, source, controller, **kwargs):
        p_list = passives or []
        token = CardInstance(
            name=name,
            card_type=CardType.UNIT,
            subtype=subtype,
            cost=0,
            base_attack=atk,
            base_defense=def_val,
            passives=p_list,
            effects=[],
            is_token=True,
            is_unique=False
        )
        controller.field_units.append(token)
        game.log("MAKE_TOKEN", {"player": controller.name, "token": name})
    return fn

def eff_buff_target(atk, def_val, keywords=None, target="self"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target == "self":
            targets = [source]
        elif target == "another":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_allies":
            targets = controller.field_units
        elif target == "all_allies_except_self":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_tokens":
            targets = [u for u in controller.field_units if u.is_token]
        
        # Simplify: if target is "another" and multiple exist, choose random
        if target == "another" and len(targets) > 0:
            targets = [random.choice(targets)]

        for t in targets:
            t.current_attack += atk
            t.current_defense += def_val
            if keywords:
                for k in keywords:
                    if k not in t.passives:
                        t.passives.append(k)
            game.log("BUFF", {"card": t.name, "atk": atk, "def": def_val})
    return fn

def eff_add_status_target(status, target_type="enemy_unit"):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        targets = []
        if target_type == "enemy_unit":
            targets = opponent.field_units
        elif target_type == "all_enemies":
            targets = opponent.field_units
        
        if targets:
            if target_type == "enemy_unit":
                t = random.choice(targets)
                if status not in t.status_effects:
                    t.status_effects.append(status)
                game.log("STATUS", {"card": t.name, "status": status.name})
            else:
                for t in targets:
                    if status not in t.status_effects:
                        t.status_effects.append(status)
                    game.log("STATUS", {"card": t.name, "status": status.name})
    return fn

def eff_add_counter(counter_type: str, amount: int, target: str = "self", subtype=None):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target == "self":
            targets = [source]
        elif target == "another":
            targets = [u for u in controller.field_units if u != source]
        elif target == "all_allies":
            targets = controller.field_units
        elif target == "all_allies_except_self":
            targets = [u for u in controller.field_units if u != source]
        elif target == "enemy":
            opponent = game.players[1 - controller.index]
            if opponent.field_units:
                targets = [random.choice(opponent.field_units)] 
        
        if subtype:
            targets = [t for t in targets if t.subtype == subtype]
            
        if target == "another" and len(targets) > 0:
            targets = [random.choice(targets)]
            
        for t in targets:
            t.counters[counter_type] = t.counters.get(counter_type, 0) + amount
            if counter_type == "power":
                t.current_attack += amount
                t.current_defense += amount
            elif counter_type == "weak":
                t.current_attack = max(0, t.current_attack - amount)
                t.current_defense = max(0, t.current_defense - amount)
            game.log("ADD_COUNTER", {"card": t.name, "type": counter_type, "amount": amount})
    return fn

def eff_immune_status_weak():
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            u.immune_status = True
            u.immune_weak = True
        game.log("IMMUNE_STATUS_WEAK", {"player": controller.name})
    return fn

def eff_no_max_hand_win_empty():
    def fn(game, source, controller, **kwargs):
        controller.no_max_hand = True
        controller.win_on_empty_deck = True
        game.log("NO_MAX_HAND_WIN_EMPTY", {"player": controller.name})
    return fn

def eff_buff_equipped_per_hand(atk_base, def_base):
    def fn(game, source, controller, **kwargs):
        bonus = len(controller.hand)
        source.current_attack += bonus
        source.current_defense += bonus
        game.log("BUFF_PER_HAND", {"card": source.name, "amount": bonus})
    return fn


def eff_sacrifice_unit_cost(count=1, min_cost=0):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source and u.cost >= min_cost]
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
                    game.log("SACRIFICE_COST", {"player": controller.name, "card": u.name, "min_cost": min_cost})
        else:
            # Failed to sacrifice - punishment? or just fizzle?
            # Usually strict requirement implies negative consequence if failed or unable to cast.
            pass
    return fn

def eff_grant_passive_subtype(subtype, passives_list):
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            if u.subtype == subtype:
                for p in passives_list:
                    if p not in u.passives:
                        u.passives.append(p)
        game.log("GRANT_PASSIVE_SUBTYPE", {"subtype": subtype.name, "passives": [p.name for p in passives_list]})
    return fn

def eff_add_counter_may_sacrifice(counter_type, resource, amount):
    def fn(game, source, controller, **kwargs):
        # Add counter
        source.counters[counter_type] = source.counters.get(counter_type, 0) + 1
        game.log("ADD_COUNTER", {"card": source.name, "type": counter_type, "amount": 1})
        
        # May sacrifice
        # AI Logic: Randomly decide 50/50? Or always if resource needed?
        if random.choice([True, False]):
            if source in controller.field_units:
                controller.field_units.remove(source)
                controller.graveyard.append(source)
                if resource == 'coins':
                    controller.coins += amount
                game.log("SACRIFICE_REWARD", {"card": source.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_unit(count: int = 1, target: str = "self_choice"):
    def fn(game, source, controller, **kwargs):
        candidates = []
        if target == "self_choice":
            candidates = controller.field_units
        elif target == "another":
            candidates = [u for u in controller.field_units if u != source]
        
        if len(candidates) >= count:
            to_sac = random.sample(candidates, count)
            for u in to_sac:
                if u in controller.field_units:
                    controller.field_units.remove(u)
                    controller.graveyard.append(u)
                    game.log("SACRIFICE", {"player": controller.name, "card": u.name})
    return fn

def eff_force_sacrifice_target(target="opponent"):
    def fn(game, source, controller, **kwargs):
        p = game.players[1 - controller.index] if target == "opponent" else controller
        if p.field_units:
            u = random.choice(p.field_units)
            p.field_units.remove(u)
            p.graveyard.append(u)
            game.log("FORCE_SACRIFICE", {"player": p.name, "card": u.name})
    return fn

def eff_destroy_target(type_str):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        targets = []
        
        # Determine potential targets based on type_str
        if type_str == 'enemy_unit':
            targets = list(opponent.field_units)
        elif type_str == 'ally_unit':
            targets = [u for u in controller.field_units if u != source]
        elif type_str == 'any_unit':
            targets = list(opponent.field_units) + [u for u in controller.field_units if u != source]
        elif type_str == 'all_enemies':
            targets = list(opponent.field_units)
        elif type_str == 'all_allies':
            targets = [u for u in controller.field_units if u != source]
        elif type_str == 'all_units':
            targets = list(opponent.field_units) + [u for u in controller.field_units if u != source]
        elif type_str == 'relic' or type_str == 'target_relic':
             pass # Relic logic placeholder
        elif type_str == 'unit': # Fallback for legacy calls
             targets = list(opponent.field_units)

        # Execute destruction
        if "all" in type_str:
            # Destroy all found
            count = 0
            for t in targets:
                if t in controller.field_units:
                     controller.field_units.remove(t)
                     controller.graveyard.append(t)
                     count += 1
                elif t in opponent.field_units:
                     opponent.field_units.remove(t)
                     opponent.graveyard.append(t)
                     count += 1
            game.log("DESTROY_ALL", {"type": type_str, "count": count})
        else:
            # Destroy one target (random for now)
            if targets:
                t = random.choice(targets)
                if t in controller.field_units:
                     controller.field_units.remove(t)
                     controller.graveyard.append(t)
                elif t in opponent.field_units:
                     opponent.field_units.remove(t)
                     opponent.graveyard.append(t)
                game.log("DESTROY", {"card": t.name})
    return fn


def eff_scry(n: int):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        game.log("SCRY", {"player": controller.name, "amount": n})
    return fn

def eff_gain_control_target(target_type: str, max_cost: int = 100):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        valid_targets = []
        if target_type == "enemy_unit":
            valid_targets = [u for u in opponent.field_units if u.cost <= max_cost]
        
        if valid_targets:
            # Simplify: Steal random valid target
            target = random.choice(valid_targets)
            opponent.field_units.remove(target)
            controller.field_units.append(target)
            target.owner_index = controller.index # Effectively change control
            game.log("CONTROL_CHANGE", {"unit": target.name, "new_controller": controller.name})
    return fn

def eff_buff_all_allies(subtype, atk, def_val, passives):
    def fn(game, source, controller, **kwargs):
        for u in controller.field_units:
            # Apply to all matching allies (including self if matches)
            if subtype is None or u.subtype == subtype or (isinstance(subtype, str) and subtype == "None"):
                u.current_attack += atk
                u.current_defense += def_val
                for p in passives:
                    if p not in u.passives:
                        u.passives.append(p)
        game.log("BUFF_ALLIES", {"player": controller.name, "atk": atk, "def": def_val})
    return fn

def eff_deck_to_reserve(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.reserve.append(card)
                game.log("DECK_TO_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_return_self_hand():
    def fn(game, source, controller, **kwargs):
        zone = None
        if source in controller.field_units:
            controller.field_units.remove(source)
            zone = "field"
        elif source in controller.graveyard:
            controller.graveyard.remove(source)
            zone = "graveyard"
        
        if zone:
            controller.hand.append(source)
            game.log("RETURN_HAND", {"card": source.name})
    return fn

def eff_if_control_subtype(subtype, min_count, effect_if_true):
    def fn(game, source, controller, **kwargs):
        count = sum(1 for u in controller.field_units if u.subtype == subtype)
        if count >= min_count:
            effect_if_true(game, source, controller, **kwargs)
    return fn

def eff_deploy_graveyard_pay_life(subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            cost = card.cost
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            controller.life_points -= cost
            game.log("DEPLOY_GRAVEYARD_PAY_LIFE", {"player": controller.name, "card": card.name, "life_loss": cost})
    return fn

def eff_deploy_from_graveyard(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.graveyard if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            controller.graveyard.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_GRAVEYARD", {"player": controller.name, "card": card.name})
    return fn

def eff_deploy_from_hand(cost_max=100):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.hand if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if candidates:
            card = random.choice(candidates)
            controller.hand.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_HAND", {"player": controller.name, "card": card.name})
    return fn

def eff_search_reserve_hand(subtype=None, cost_max=100):
    def fn(game, source, controller, **kwargs):
        candidates = controller.reserve
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        if cost_max < 100:
            candidates = [c for c in candidates if c.cost <= cost_max]
        
        if candidates:
            card = random.choice(candidates)
            controller.reserve.remove(card)
            controller.hand.append(card)
            game.log("SEARCH_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_deploy_from_reserve(cost_max=100, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = [c for c in controller.reserve if c.card_type == CardType.UNIT and c.cost <= cost_max]
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        if candidates:
            card = random.choice(candidates)
            controller.reserve.remove(card)
            controller.field_units.append(card)
            game.log("DEPLOY_RESERVE", {"player": controller.name, "card": card.name})
    return fn

def eff_erase_graveyard(n: int, subtype=None):
    def fn(game, source, controller, **kwargs):
        candidates = controller.graveyard
        if subtype:
            candidates = [c for c in candidates if c.subtype == subtype]
        
        count = min(len(candidates), n)
        if count > 0:
            to_erase = random.sample(candidates, count)
            for c in to_erase:
                controller.graveyard.remove(c)
                game.log("ERASE_GRAVEYARD", {"player": controller.name, "card": c.name})
    return fn

def eff_return_target_hand(target_type="enemy"):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        if target_type == "enemy":
            if opponent.field_units:
                t = random.choice(opponent.field_units)
                opponent.field_units.remove(t)
                opponent.hand.append(t)
                game.log("BOUNCE", {"player": opponent.name, "card": t.name})
    return fn

def eff_if_lost_life_turn(effect_true):
    def fn(game, source, controller, **kwargs):
        # Assuming game tracks this or we check history
        if getattr(controller, "life_lost_this_turn", False):
             effect_true(game, source, controller, **kwargs)
    return fn

def eff_foreach_graveyard(subtype, effect_per_card):
    def fn(game, source, controller, **kwargs):
        count = 0
        for c in controller.graveyard:
            if c.subtype == subtype:
                count += 1
        
        for _ in range(count):
            effect_per_card(game, source, controller, **kwargs)
    return fn

def eff_deploy_self():
    def fn(game, source, controller, **kwargs):
        # Determine current zone
        zone = None
        if source in controller.hand:
            controller.hand.remove(source)
            zone = "hand"
        elif source in controller.graveyard:
            controller.graveyard.remove(source)
            zone = "graveyard"
        elif source in controller.reserve:
            controller.reserve.remove(source)
            zone = "reserve"
            
        if zone:
            controller.field_units.append(source)
            game.log("DEPLOY_SELF", {"player": controller.name, "card": source.name, "from": zone})
    return fn

def eff_erase_top_deck(n: int):
    def fn(game, source, controller, **kwargs):
        for _ in range(n):
            if controller.deck:
                card = controller.deck.pop(0)
                # Erase means remove from game, so not adding to graveyard
                game.log("ERASE_DECK", {"player": controller.name, "card": card.name})
    return fn

def eff_foreach_ally(subtype, effect_per_card):
    def fn(game, source, controller, **kwargs):
        count = 0
        for u in controller.field_units:
            if u.subtype == subtype:
                count += 1
        
        for _ in range(count):
            effect_per_card(game, source, controller, **kwargs)
    return fn

def eff_scry_complex(n: int):
    def fn(game, source, controller, **kwargs):
        if not controller.deck: return
        # Logic to look at top N and move to top/bottom
        # Simplified: just log for now, or move top to bottom randomly?
        # A real implementation would ask user.
        # For AI/Auto: 50% chance to keep, 50% to bottom?
        # Let's just log "Scry" and maybe move 1 to bottom if it's bad?
        # We don't have "bad" definition.
        # Just Log.
        game.log("SCRY", {"player": controller.name, "amount": n})
    return fn

def eff_pay_life_draw(life_cost: int, draw_count: int):
    def fn(game, source, controller, **kwargs):
        if controller.life_points > life_cost:
            controller.life_points -= life_cost
            controller.life_lost_this_turn += life_cost
            for _ in range(draw_count):
                controller.draw()
            game.log("PAY_LIFE_DRAW", {"player": controller.name, "cost": life_cost, "draw": draw_count})
    return fn

def eff_exhaust_target(target_type: str = "another"):
    def fn(game, source, controller, **kwargs):
        targets = []
        if target_type == "another":
            targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            game.log("EXHAUST", {"card": t.name})
            return True # Success
        return False
    return fn

def eff_exhaust_gain_resource(target_type: str, resource: str, amount: int):
    def fn(game, source, controller, **kwargs):
        targets = [u for u in controller.field_units if u != source and not u.activated_this_turn]
        if targets:
            t = random.choice(targets)
            t.activated_this_turn = True
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("EXHAUST_GAIN", {"card": t.name, "resource": resource, "amount": amount})
    return fn

def eff_sacrifice_gain_resource(amount: int, resource: str):
    def fn(game, source, controller, **kwargs):
        candidates = [u for u in controller.field_units if u != source]
        if candidates:
            u = random.choice(candidates)
            controller.field_units.remove(u)
            controller.graveyard.append(u)
            if resource == "coins":
                controller.coins += amount
            elif resource == "cards":
                 for _ in range(amount): controller.draw()
            game.log("SACRIFICE_GAIN", {"card": u.name, "resource": resource, "amount": amount})
    return fn

def eff_static_debuff_enemies(atk_penalty, def_penalty):
    def fn(game, source, controller, **kwargs):
        opponent = game.players[1 - controller.index]
        for u in opponent.field_units:
             u.current_attack = max(0, u.current_attack - atk_penalty)
             u.current_defense = max(0, u.current_defense - def_penalty)
        game.log("DEBUFF_ENEMIES", {"atk": atk_penalty, "def": def_penalty})
    return fn

def eff_while_control_buff_self(subtype_str, atk, def_val):
    def fn(game, source, controller, **kwargs):
        has_subtype = any(u.subtype.value == subtype_str and u != source for u in controller.field_units)
        if has_subtype:
            source.current_attack += atk
            source.current_defense += def_val
            game.log("CONDITIONAL_BUFF", {"card": source.name})
    return fn

def eff_give_subtype_passive(subtype, passive_enum):
    def fn(game, source, controller, **kwargs):
        targets = []
        if subtype == "CardSubtype.SOLDIER":
             targets = [u for u in controller.field_units if u.subtype.value == "soldier"]
        elif subtype == "CardSubtype.BEAST":
             targets = [u for u in controller.field_units if u.subtype.value == "beast"]
        
        for t in targets:
             if passive_enum not in t.passives:
                 t.passives.append(passive_enum)
        game.log("GIVE_PASSIVE", {"subtype": subtype, "passive": passive_enum.name})
    return fn

def eff_damage_scaling(base_amount, scaling_factor, source_type, target_type):
    def fn(game, source, controller, **kwargs):
        count = 0
        if source_type == 'all_units':
            # Count all units on board
            count = len(game.players[0].field_units) + len(game.players[1].field_units)
        elif source_type == 'all_allies':
            count = len(controller.field_units)
        
        damage = base_amount + (count * scaling_factor)
        
        targets = []
        if target_type == 'enemy_unit':
             opponent = game.players[1 - controller.index]
             if opponent.field_units:
                 targets = [random.choice(opponent.field_units)]
        
        for t in targets:
            t.damage_taken += damage
            game.log("DAMAGE_SCALING", {"target": t.name, "amount": damage, "count": count})
    return fn

def eff_reveal_top_and_add_to_hand(count=1):
    def fn(game, source, controller, **kwargs):
        for _ in range(count):
            if controller.deck:
                card = controller.deck.pop(0)
                controller.hand.append(card)
                game.log("REVEAL_ADD", {"player": controller.name, "card": card.name})
    return fn

def eff_draw_per_coins_spent(amount=1, per_coins=3):
    def fn(game, source, controller, **kwargs):
        # Placeholder as tracking coins spent is not implemented
        # Assume 0 or implement simple tracking if possible
        spent = getattr(controller, 'coins_spent_this_turn', 0)
        draws = (spent // per_coins) * amount
        if draws > 0:
            for _ in range(draws):
                controller.draw()
            game.log("DRAW_COINS", {"player": controller.name, "amount": draws, "spent": spent})
    return fn

# --- Card Definitions ---

ALL_CARDS = []

"""

    with open("cards.py", "w", encoding="utf-8") as f:
        f.write(header)
        
        with open("CARTAS.csv", "r", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                name = row['Name']
                name = name.replace('"', '')
                
                cost = 0
                try: cost = int(row['Cost'])
                except: pass
                    
                atk = 0
                try: atk = int(row['Atk'])
                except: pass
                    
                def_val = 0
                try: def_val = int(row['Def'])
                except: pass
                
                subtype_str = row['Subtype'].upper()
                valid_subtypes = ["BIRD", "BEAST", "MERCHANT", "SOLDIER", "DEMON", "RAT", "NOBLE", "MAGE", "ANGEL", "WURM", "PLANT", "TOKEN", "EQUIP"]
                subtype_enum = f"CardSubtype.{subtype_str}" if subtype_str in valid_subtypes else "CardSubtype.NULL"

                rarity_str = row['Rarity'].upper()
                rarity_enum = f"Rarity.{rarity_str}" if rarity_str in ["COMMON", "RARE", "EPIC", "UNIQUE"] else "Rarity.COMMON"
                
                # Card Type
                raw_subtype = row['Subtype']
                if raw_subtype == "Support":
                    c_type = "CardType.SUPPORT"
                    subtype_enum = "CardSubtype.NULL"
                elif raw_subtype == "Relic":
                    c_type = "CardType.RELIC"
                else:
                    c_type = "CardType.UNIT"
                
                # Passives
                keywords = row['Keywords']
                passives_list = []
                if keywords and keywords.lower() != "none":
                    ks = keywords.split(",")
                    for k in ks:
                        k = k.strip().upper()
                        if k == "FLY": passives_list.append("PassiveEffect.FLY")
                        elif k == "DASH": passives_list.append("PassiveEffect.DASH")
                        elif k == "OVERRUN": passives_list.append("PassiveEffect.OVERRUN")
                        elif k == "TENACITY": passives_list.append("PassiveEffect.TENACITY")
                        elif "HIRE" in k: passives_list.append("PassiveEffect.HIRE")
                
                # Scan description for extra passives
                desc_lower = row['Effect'].lower()
                if "can't be attacked" in desc_lower and "while defending" in desc_lower:
                    passives_list.append("PassiveEffect.TAUNT")
                if "immune to opponent effects" in desc_lower:
                    passives_list.append("PassiveEffect.HEXPROOF")
                if "immune to status" in desc_lower:
                    passives_list.append("PassiveEffect.STATUS_IMMUNITY")

                passives_code = "[" + ", ".join(passives_list) + "]"
                
                # Effects
                effect_text = row['Effect']
                effects_code = map_text_to_effects(effect_text)
                
                f.write(f"ALL_CARDS.append(CardTemplate(\n")
                f.write(f"    name=\"{name}\",\n")
                f.write(f"    card_type={c_type},\n")
                f.write(f"    subtype={subtype_enum},\n")
                f.write(f"    cost={cost},\n")
                f.write(f"    rarity={rarity_enum},\n")
                f.write(f"    base_attack={atk},\n")
                f.write(f"    base_defense={def_val},\n")
                f.write(f"    passives={passives_code},\n")
                f.write(f"    effects={effects_code},\n")
                f.write(f"    is_token=False,\n")
                f.write(f"    is_unique={str(rarity_str == 'UNIQUE')}\n")
                f.write(f"))\n\n")
        
        f.write("\nCARD_TEMPLATES = ALL_CARDS\n")

if __name__ == "__main__":
    main()
