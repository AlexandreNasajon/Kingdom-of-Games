import os
import time
from datetime import datetime

from ai_env import KOGEnvironment, _describe_action
from mcts_agent import AlphaMCTSAgent, MCTSAgent
from deck_builder import build_random_deck
from actions import (
    PlayCardAction, UnitAttackAction, UnitDefendAction, UnitAbilityAction,
    EndPhaseAction, ChooseTargetAction, ChooseCardAction, ChooseYesNoAction,
    AttachRelicAction
)


def _deck_fn_from_decklist(dl):
    def _fn():
        # Return copies to avoid mutation
        return list(dl.deck), list(dl.reserve)
    return _fn


def main():
    # Build two random decks
    dl0 = build_random_deck()
    dl1 = build_random_deck()

    env = KOGEnvironment(
        deck0_fn=_deck_fn_from_decklist(dl0),
        deck1_fn=_deck_fn_from_decklist(dl1),
        max_turns=300,
    )

    # Prepare AlphaGo agents (fallback to classic MCTS if torch/net unavailable)
    try:
        model_path = "checkpoints/best_model.pth"
        agent0 = AlphaMCTSAgent(model_path=model_path if os.path.exists(model_path) else None,
                                simulations=75, verbose=False)
        agent1 = AlphaMCTSAgent(model_path=model_path if os.path.exists(model_path) else None,
                                simulations=75, verbose=False)
        label = "AlphaGo vs AlphaGo"
    except Exception:
        agent0 = MCTSAgent(simulations=150, verbose=False)
        agent1 = MCTSAgent(simulations=150, verbose=False)
        label = "Classic MCTS fallback (Torch/Model missing)"

    obs, info = env.reset()

    # Logging setup
    os.makedirs("logs", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join("logs", f"alphago_match_{ts}.txt")

    with open(log_path, "w", encoding="utf-8") as f:
        p0 = env.game.players[0]
        p1 = env.game.players[1]
        f.write(f"Alpha Match: {label}\n")
        f.write(f"Deck P0: {[c.name for c in dl0.deck]}\n")
        f.write(f"Reserve P0: {[c.name for c in dl0.reserve]}\n")
        f.write(f"Deck P1: {[c.name for c in dl1.deck]}\n")
        f.write(f"Reserve P1: {[c.name for c in dl1.reserve]}\n")
        f.write("============================================\n")

        done = False
        step_idx = 0
        last_event_len = 0
        stats = {
            0: {"Play": 0, "Attack": 0, "Defend": 0, "Ability": 0, "Attach": 0, "Pass": 0,
                "ChooseTarget": 0, "ChooseCard": 0, "ChooseYesNo": 0,
                "UnitPlayed": 0, "RelicPlayed": 0, "RelicAttached": 0,
                "DirectAttacks": 0, "Combats": 0, "UnitsDestroyed": 0,
                "CardsDrawn": 0, "LifeLost": 0},
            1: {"Play": 0, "Attack": 0, "Defend": 0, "Ability": 0, "Attach": 0, "Pass": 0,
                "ChooseTarget": 0, "ChooseCard": 0, "ChooseYesNo": 0,
                "UnitPlayed": 0, "RelicPlayed": 0, "RelicAttached": 0,
                "DirectAttacks": 0, "Combats": 0, "UnitsDestroyed": 0,
                "CardsDrawn": 0, "LifeLost": 0},
        }
        while not done:
            step_idx += 1
            pi = env.game.active_player_index

            # Select agent
            agent = agent0 if pi == 0 else agent1

            # Action
            if hasattr(agent, "select_action"):
                action_idx = agent.select_action(obs, env.legal_actions, env.game, pi)
            else:
                action_idx = agent.select_action(obs, env.legal_actions)
            action = env.legal_actions[action_idx]

            # Log chosen action (per-step)
            desc = _describe_action(action, env.game)
            f.write(f"[Step {step_idx}] P{pi} {env.game.players[pi].name}: {desc}\n")

            if isinstance(action, PlayCardAction):
                stats[pi]["Play"] += 1
            elif isinstance(action, UnitAttackAction):
                stats[pi]["Attack"] += 1
            elif isinstance(action, UnitDefendAction):
                stats[pi]["Defend"] += 1
            elif isinstance(action, UnitAbilityAction):
                stats[pi]["Ability"] += 1
            elif isinstance(action, AttachRelicAction):
                stats[pi]["Attach"] += 1
            elif isinstance(action, EndPhaseAction):
                stats[pi]["Pass"] += 1
            elif isinstance(action, ChooseTargetAction):
                stats[pi]["ChooseTarget"] += 1
            elif isinstance(action, ChooseCardAction):
                stats[pi]["ChooseCard"] += 1
            elif isinstance(action, ChooseYesNoAction):
                stats[pi]["ChooseYesNo"] += 1

            # Apply
            obs, reward, terminated, truncated, info = env.step(action_idx)
            done = terminated or truncated

            # Append all new game events since last step for precise context
            if getattr(env.game, "event_log", None):
                new_events = env.game.event_log[last_event_len:]
                for ev in new_events:
                    f.write(f"  -> {ev}\n")
                    evs = str(ev)
                    if "[DRAW]" in evs:
                        if "player=Player0" in evs:
                            stats[0]["CardsDrawn"] += 1
                        elif "player=Player1" in evs:
                            stats[1]["CardsDrawn"] += 1
                    if "[UNIT_PLAYED]" in evs:
                        if "player=Player0" in evs:
                            stats[0]["UnitPlayed"] += 1
                        elif "player=Player1" in evs:
                            stats[1]["UnitPlayed"] += 1
                    if "[RELIC_PLAYED]" in evs:
                        if "player=Player0" in evs:
                            stats[0]["RelicPlayed"] += 1
                        elif "player=Player1" in evs:
                            stats[1]["RelicPlayed"] += 1
                    if "[RELIC_ATTACHED]" in evs:
                        stats[pi]["RelicAttached"] += 1
                    if "[DIRECT_ATTACK]" in evs:
                        stats[pi]["DirectAttacks"] += 1
                    if "[COMBAT]" in evs:
                        stats[pi]["Combats"] += 1
                    if "[UNIT_DESTROYED]" in evs:
                        if "player=Player0" in evs:
                            stats[0]["UnitsDestroyed"] += 1
                        elif "player=Player1" in evs:
                            stats[1]["UnitsDestroyed"] += 1
                    if "[LIFE_LOST]" in evs:
                        if "player=Player0" in evs:
                            stats[0]["LifeLost"] += 1
                        elif "player=Player1" in evs:
                            stats[1]["LifeLost"] += 1
                last_event_len = len(env.game.event_log)

        # Winner
        winner = info.get("winner", None)
        if winner is None:
            f.write("\nResult: DRAW / TRUNCATED\n")
        else:
            f.write(f"\nResult: WINNER P{winner} ({env.game.players[winner].name})\n")
            cause = None
            if getattr(env.game, "event_log", None):
                for ev in reversed(env.game.event_log):
                    s = str(ev)
                    if "[GAME_OVER]" in s and "reason=" in s:
                        try:
                            cause = s.split("reason=")[1].split()[0]
                        except Exception:
                            cause = None
                        break
            if cause:
                f.write(f"Cause of winning: {cause}\n")
            else:
                f.write("Cause of winning: unknown\n")

        total_steps = step_idx
        f.write("\n=== Summary ===\n")
        for i in [0, 1]:
            s = stats[i]
            f.write(f"P{i} {env.game.players[i].name}:\n")
            f.write(f"  Steps: {sum([s['Play'], s['Attack'], s['Defend'], s['Ability'], s['Attach'], s['Pass'], s['ChooseTarget'], s['ChooseCard'], s['ChooseYesNo']])}\n")
            f.write(f"  Plays: {s['Play']} | Attacks: {s['Attack']} | Defends: {s['Defend']} | Abilities: {s['Ability']} | Attach: {s['Attach']} | Passes: {s['Pass']}\n")
            f.write(f"  Choices: Target={s['ChooseTarget']} Card={s['ChooseCard']} YesNo={s['ChooseYesNo']}\n")
            f.write(f"  Units Played: {s['UnitPlayed']} | Relics Played: {s['RelicPlayed']} | Relics Attached: {s['RelicAttached']}\n")
            f.write(f"  Direct Attacks: {s['DirectAttacks']} | Combats: {s['Combats']} | Units Destroyed: {s['UnitsDestroyed']}\n")
            f.write(f"  Cards Drawn: {s['CardsDrawn']} | Life Lost Events: {s['LifeLost']}\n")
        f.write(f"Total Steps: {total_steps}\n")

    print(f"Match complete. Log written to: {log_path}")


if __name__ == "__main__":
    main()
