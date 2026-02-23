
import os
import sys
import time
from typing import List, Optional

try:
    import numpy
except ImportError:
    print("Error: 'numpy' is not installed.")
    print("Please run: pip install numpy")
    print("Or run the included 'run_game.bat' file.")
    sys.exit(1)

from ai_env import KOGEnvironment, _describe_action
from game import Game, Player, CardInstance
from enums import Zone, CardType, PassiveEffect
from mcts_agent import MCTSAgent, AlphaMCTSAgent

PASSIVE_DESCRIPTIONS = {
    PassiveEffect.FLY: "Can only be blocked by units with Fly.",
    PassiveEffect.OVERRUN: "Excess attack damage is dealt to opponent.",
    PassiveEffect.TENACITY: "Wins combat ties.",
    PassiveEffect.DASH: "Can attack/activate immediately.",
    PassiveEffect.MULTI_ATTACK: "Can attack twice each turn.",
}
from deck_builder import ARCHETYPE_BUILDERS, get_decklist, DeckList, generate_deck_name, build_random_deck
from actions import Action

# ─────────────────────────────────────────────────────────────
# VISUALIZATION UTILS
# ─────────────────────────────────────────────────────────────

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def print_centered(text: str, width: int = 80):
    print(text.center(width))

def format_card_short(card: CardInstance) -> str:
    """Returns a short string representation of a card for the field."""
    base = f"[{card.name}]"
    if card.card_type == CardType.UNIT:
        # Calculate current stats (including buffs/debuffs)
        atk = card.attack
        defn = card.defense
        
        stats = f"{atk}/{defn}"
        
        # Show damage if defense is reduced from base (simplified check)
        # Note: CardInstance.defense property already calculates current defense.
        # 'damage' isn't a direct attribute, but temp_def_reduction tracks damage/debuffs for the turn.
        if card.temp_def_reduction > 0:
            stats += f"(-{card.temp_def_reduction})"
            
        status = []
        if card.is_defending: status.append("DEF")
        if card.activated_this_turn: status.append("USED")
        if card.is_paralyzed(): status.append("PAR")
        if card.is_poisoned(): status.append("PSN")
        if card.is_burned(): status.append("BRN")
        
        status_str = " " + ",".join(status) if status else ""
        return f"{base} {stats}{status_str}"
    elif card.card_type == CardType.RELIC:
        return f"{base} (Relic)"
    else:
        return base

def format_log_entry(log) -> str:
    """Format a GameEvent object into a human-readable string."""
    etype = log.event_type
    data = log.data
    
    if etype == "GAME_START":
        return f"=== GAME START: {data.get('p0')} vs {data.get('p1')} ==="
    elif etype == "PHASE_START":
        return f"--- {data.get('phase')} Phase ({data.get('player')}) ---"
    elif etype == "DRAW":
        return f"{data.get('player')} drew {data.get('card')}"
    elif etype == "UNIT_PLAYED":
        return f"{data.get('player')} played UNIT: {data.get('card')}"
    elif etype == "RELIC_PLAYED":
        return f"{data.get('player')} played RELIC: {data.get('card')}"
    elif etype == "SUPPORT_PLAYED":
        return f"{data.get('player')} played SUPPORT: {data.get('card')}"
    elif etype == "DIRECT_ATTACK":
        return f"⚔️ {data.get('attacker')} attacked DIRECTLY for {data.get('damage')} dmg (Opp LP: {data.get('lp')})"
    elif etype == "COMBAT":
        return f"⚔️ {data.get('attacker')} ({data.get('atk')}) attacked {data.get('defender')} ({data.get('def')})"
    elif etype == "UNIT_DESTROYED":
        return f"💀 {data.get('unit')} ({data.get('player')}) was destroyed"
    elif etype == "SACRIFICED":
        return f"💀 {data.get('unit')} ({data.get('player')}) was sacrificed"
    elif etype == "DAMAGE_TO_UNIT":
        return f"💥 {data.get('unit')} took {data.get('damage')} damage"
    elif etype == "PLAYER_DAMAGED":
        return f"💥 {data.get('player')} took {data.get('damage')} damage (LP: {data.get('lp')})"
    elif etype == "CURED":
        return f"✨ {data.get('unit')} was cured"
    elif etype == "GAIN_CONTROL":
        return f"🎣 {data.get('to')} gained control of {data.get('unit')}"
    elif etype == "ABILITY_ACTIVATED":
        return f"⚡ {data.get('player')} activated ability of {data.get('unit')}"
    elif etype == "DEFEND_DECLARED":
        return f"🛡️ {data.get('unit')} is defending"
    elif etype == "RELIC_ATTACHED":
        return f"🔗 {data.get('relic')} attached to {data.get('unit')}"
    elif etype == "TOKEN_CREATED":
        return f"🌱 {data.get('owner')} created token: {data.get('token')}"
    elif etype == "GAME_OVER":
        return f"🏆 GAME OVER! Winner: {data.get('winner')} (Reason: {data.get('reason')})"
    else:
        # Fallback for unknown events
        return str(log)

def render_game_state(game: Game, player_idx: int):
    """
    Renders the game state from the perspective of player_idx.
    """
    me = game.players[player_idx]
    opp = game.players[1 - player_idx]

    width = 80
    print("\n" + "="*width)
    
    # ─── OPPONENT AREA ───
    print_centered(f"OPPONENT: {opp.name} (Arch: {getattr(opp, 'archetype_name', 'Unknown')})", width)
    print_centered(f"Life: {opp.life_points} | Coins: {opp.coins} | Hand: {len(opp.hand)} | Deck: {len(opp.deck)}", width)
    print("-" * width)
    
    # Opponent Field (Back row: Relics)
    if opp.field_relics:
        print("  Opp. Relics: " + ", ".join(format_card_short(c) for c in opp.field_relics))
    else:
        print("  Opp. Relics: (Empty)")
        
    # Opponent Field (Front row: Units)
    if opp.field_units:
        print("  Opp. Units:  " + ", ".join(format_card_short(c) for c in opp.field_units))
    else:
        print("  Opp. Units:  (Empty)")
        
    print("\n" + " " * 35 + "VS" + " " * 35 + "\n")
    
    # ─── PLAYER AREA ───
    # Player Field (Front row: Units)
    if me.field_units:
        print("  Your Units:  " + ", ".join(format_card_short(c) for c in me.field_units))
    else:
        print("  Your Units:  (Empty)")

    # Player Field (Back row: Relics)
    if me.field_relics:
        print("  Your Relics: " + ", ".join(format_card_short(c) for c in me.field_relics))
    else:
        print("  Your Relics: (Empty)")
        
    print("-" * width)
    print_centered(f"PLAYER: {me.name} (Arch: {getattr(me, 'archetype_name', 'Unknown')})", width)
    print_centered(f"Life: {me.life_points} | Coins: {me.coins} | Deck: {len(me.deck)} | Grave: {len(me.graveyard)}", width)
    
    # Player Hand
    print("\n  HAND:")
    for i, card in enumerate(me.hand):
        # Line 1: [Index] Name (Cost) Type - Subtype
        subtype_str = f" - {card.subtype.name}" if card.subtype.name != "NULL" else ""
        print(f"    [{i}] {card.name} ({card.cost}) {card.card_type.name}{subtype_str}")
        
        # Line 2: Stats (if Unit)
        details = []
        if card.card_type == CardType.UNIT:
            details.append(f"ATK: {card.attack} DEF: {card.defense}")
            
        # Passives (Names only)
        if card.passives:
            passives = ", ".join([p.name for p in card.passives])
            details.append(f"Passives: {passives}")
            
        # Rarity
        if card.template:
            details.append(f"Rarity: {card.template.rarity.name}")
        
        if details:
            print(f"        {' | '.join(details)}")

        # Passive Descriptions
        if card.passives:
            for p in card.passives:
                if p in PASSIVE_DESCRIPTIONS:
                     print(f"        [{p.name.title()}]: {PASSIVE_DESCRIPTIONS[p]}")
            
        # Effects
        if card.template and card.template.effects:
            for effect in card.template.effects:
                desc = effect.description
                if desc:
                    print(f"        [{effect.trigger.name.title()}]: {desc}")

        # Line 3: Flavor Text (optional)
        if card.template and card.template.flavor_text:
            print(f"        \"{card.template.flavor_text}\"")
        
    print("="*width + "\n")
    print(f"Turn: {game.turn_number} | Phase: {game.phase.name} | Active Player: {game.players[game.active_player_index].name}")
    
    # Print recent logs (last 10)
    print("\nGAME LOGS:")
    logs = game.event_log[-10:] if hasattr(game, 'event_log') else []
    if logs:
        for log in logs:
            print(f"  {format_log_entry(log)}")
    else:
        print("  (No logs yet)")
    print("-" * width)


def print_new_logs(game, last_log_len):
    """Prints any new logs since last_log_len."""
    if not hasattr(game, 'event_log'): return last_log_len
    
    current_len = len(game.event_log)
    if current_len > last_log_len:
        new_logs = game.event_log[last_log_len:]
        print("\n  >>> EVENTS >>>")
        for log in new_logs:
            print(f"  {format_log_entry(log)}")
        print("  <<<<<<<<<<<<<<\n")
    return current_len

# ─────────────────────────────────────────────────────────────
# HUMAN AGENT
# ─────────────────────────────────────────────────────────────

class HumanAgent:
    def select_action(self, obs, legal_actions: List[Action], game: Game, player_index: int) -> int:
        render_game_state(game, player_index)
        
        print("\nAVAILABLE ACTIONS:")
        for i, action in enumerate(legal_actions):
            desc = _describe_action(action, game)
            print(f"  {i}: {desc}")
            
        while True:
            try:
                choice = input(f"\nSelect action (0-{len(legal_actions)-1}): ").strip()
                if not choice: continue
                idx = int(choice)
                if 0 <= idx < len(legal_actions):
                    return idx
                else:
                    print("Invalid index.")
            except ValueError:
                print("Please enter a number.")
            except KeyboardInterrupt:
                print("\nGame aborted.")
                sys.exit(0)

# ─────────────────────────────────────────────────────────────
# MAIN CLI
# ─────────────────────────────────────────────────────────────

def generate_deck_options(n: int = 6):
    """
    Generate n random deck options and return a list of (name, deck_fn).
    Names are generated from the actual card lists and deduplicated.
    """
    options = []
    seen = set()
    for _ in range(n):
        dl = build_random_deck()
        name = generate_deck_name(dl)
        base = name
        k = 1
        while name in seen:
            k += 1
            name = f"{base} #{k}"
        seen.add(name)
        def make_deck_fn(dl=dl):
            def _fn():
                return list(dl.deck), list(dl.reserve)
            return _fn
        options.append((name, make_deck_fn()))
    return options

def choose_deck_option(prompt: str, options):
    print(f"\n{prompt}")
    for i, (name, _) in enumerate(options):
        print(f"  {i+1}. {name}")
    while True:
        try:
            choice = input(f"Choose deck (1-{len(options)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(options):
                return options[idx]
        except ValueError:
            pass
        print("Invalid choice. Try again.")

def run_cli_game():
    clear_screen()
    print("Welcome to Kingdom of Games CLI!")
    print("================================")
    
    # 1. Setup Player: present generated deck options with descriptive names
    player_options = generate_deck_options(6)
    player_name, player_deck_fn = choose_deck_option("Select YOUR Deck:", player_options)
    
    # 2. Setup Opponent: independent generated options
    opp_options = generate_deck_options(6)
    opp_name, opp_deck_fn = choose_deck_option("Select OPPONENT Deck:", opp_options)
    
    print("\nSelect Opponent Difficulty:")
    print("  1. Greedy Agent (Fast, simple heuristics)")
    print("  2. Classic MCTS Agent (Slow, thinks ahead)")
    print("  3. AlphaZero Agent (Trained Neural Network)")
    
    while True:
        opp_choice = input("Choice (1-3): ").strip()
        if opp_choice == "1":
            opponent = "Greedy"
            from ai_env import GreedyAgent
            opp_agent = GreedyAgent()
            break
        elif opp_choice == "2":
            opponent = "Classic MCTS"
            sims = input("  Simulations per turn (default 50): ").strip()
            sims = int(sims) if sims.isdigit() else 50
            opp_agent = MCTSAgent(simulations=sims, verbose=True)
            break
        elif opp_choice == "3":
            opponent = "AlphaZero"
            sims = input("  Simulations per turn (default 50): ").strip()
            sims = int(sims) if sims.isdigit() else 50
            
            model_path = "checkpoints/best_model.pth"
            if not os.path.exists(model_path):
                print(f"Warning: Model not found at {model_path}. Using random initialization.")
            
            opp_agent = AlphaMCTSAgent(model_path=model_path, simulations=sims, verbose=True)
            break
            
    # Initialize Environment
    # Note: KOGEnvironment expects deck functions
    env = KOGEnvironment(
        deck0_fn=player_deck_fn,
        deck1_fn=opp_deck_fn,
        max_turns=200
    )
    
    human = HumanAgent()
    
    obs, info = env.reset()

    # Assign names/metadata for rendering
    env.game.players[0].name = "YOU"
    env.game.players[1].name = f"AI ({opponent})"

    p0 = env.game.players[0]
    p1 = env.game.players[1]
    dl0 = DeckList(deck=[c.template for c in p0.deck], reserve=[c.template for c in p0.reserve])
    dl1 = DeckList(deck=[c.template for c in p1.deck], reserve=[c.template for c in p1.reserve])
    name0 = generate_deck_name(dl0)
    name1 = generate_deck_name(dl1)
    if name0 == name1:
        name0 = f"{name0} (You)"
        name1 = f"{name1} (AI)"
    env.game.players[0].archetype_name = name0
    env.game.players[1].archetype_name = name1
    
    print(f"\nStarting Game: You ({name0}) vs {opponent} ({name1})...")
    time.sleep(1)
    
    last_log_len = 0
    done = False
    
    while not done:
        active_idx = env.game.active_player_index
        
        # Track logs before action
        last_log_len = len(env.game.event_log) if hasattr(env.game, 'event_log') else 0
        
        if active_idx == 0:
            # Human's turn
            action_idx = human.select_action(obs, env.legal_actions, env.game, active_idx)
        else:
            # AI's turn
            print(f"\nAI ({opponent}) is thinking...")
            # Check if agent expects game/player_index
            if isinstance(opp_agent, MCTSAgent) or opponent == "Greedy":
                 # Both our MCTS and Greedy implementations now support the extended signature
                 # (Greedy was updated in ai_env.py? No, let's check. 
                 # The user code for Greedy in ai_env.py seems to support it or not?
                 # Wait, ai_env.py's run_game handles the dispatch. 
                 # Here we are calling select_action directly.)
                 
                 # Let's inspect GreedyAgent signature in ai_env.py or wherever it is defined.
                 # The Read tool output for ai_env.py showed GreedyAgent.select_action taking (obs, legal_actions, game, player_index).
                 # So we are good.
                 action_idx = opp_agent.select_action(obs, env.legal_actions, env.game, active_idx)
            else:
                 action_idx = opp_agent.select_action(obs, env.legal_actions)
                 
            # Describe AI move
            action = env.legal_actions[action_idx]
            desc = _describe_action(action, env.game)
            print(f"AI plays: {desc}")
            time.sleep(1.5) # Pause so human can see what happened
            
        obs, reward, terminated, truncated, info = env.step(action_idx)
        
        # Show what happened!
        print_new_logs(env.game, last_log_len)
        
        done = terminated or truncated
        
        if done:
            render_game_state(env.game, 0) # Show final state
            winner = info["winner"]
            if winner == 0:
                print("\n\nVICTORY! You defeated the AI!")
            elif winner == 1:
                print("\n\nDEFEAT! The AI crushed you.")
            else:
                print("\n\nDRAW!")

if __name__ == "__main__":
    try:
        run_cli_game()
    except KeyboardInterrupt:
        print("\nBye!")
