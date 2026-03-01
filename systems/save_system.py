import json
import os
from cards import ALL_CARDS


def save_game(game_data):
    data = {
        "coins": game_data.coins,
        "inventory": [c.name for c in game_data.inventory],
        "decks": [{"name": d.name, "cards": [c.name for c in d.cards]} for d in game_data.decks],
        "active_deck_index": game_data.active_deck_index,
        "shop_first_time": game_data.shop_first_time,
        "tournament_rank": game_data.tournament_rank,
        "current_league": game_data.current_league,
        "position": {"x": game_data.grid_x, "y": game_data.grid_y},
        "quest_flags": game_data.quest_flags,
        "card_prices": game_data.economy.card_prices if game_data.economy else {},
        "qol_settings": getattr(game_data, "qol_settings", {}),
    }
    with open("save_data.json", "w") as f:
        json.dump(data, f, indent=2)


def load_game(game_data):
    if not os.path.exists("save_data.json"):
        return False
    try:
        with open("save_data.json", "r") as f:
            data = json.load(f)
        game_data.coins = data.get("coins", 100)
        game_data.shop_first_time = data.get("shop_first_time", True)
        game_data.active_deck_index = data.get("active_deck_index", 0)
        game_data.tournament_rank = data.get("tournament_rank", 0)
        game_data.current_league = data.get("current_league", "Bronze")
        game_data.quest_flags = data.get("quest_flags", {})
        game_data.qol_settings = data.get("qol_settings", getattr(game_data, "qol_settings", {}))

        from systems.economy import Economy
        game_data.economy = Economy()
        game_data.economy.card_prices = data.get("card_prices", {})
        if not game_data.economy.card_prices:
            game_data.economy.initialize_prices()

        game_data.inventory = []
        for name in data.get("inventory", []):
            card = next((c for c in ALL_CARDS if c.name == name), None)
            if card:
                game_data.inventory.append(card)

        from states.overworld_state import Deck
        game_data.decks = []
        for d_data in data.get("decks", []):
            deck = Deck(d_data["name"])
            for name in d_data.get("cards", []):
                card = next((c for c in ALL_CARDS if c.name == name), None)
                if card:
                    deck.add_card(card)
            game_data.decks.append(deck)

        pos = data.get("position", {"x": 10, "y": 7})
        game_data.grid_x = pos["x"]
        game_data.grid_y = pos["y"]
        return True
    except Exception as e:
        print(f"Error loading save: {e}")
        return False
