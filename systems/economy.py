import random
from cards import ALL_CARDS, Rarity


class Economy:
    def __init__(self):
        self.card_prices = {}
        self.price_history = {}

    def initialize_prices(self):
        for card in ALL_CARDS:
            if card.rarity == Rarity.COMMON:
                price = random.randint(1, 5)
            elif card.rarity == Rarity.RARE:
                price = random.randint(10, 100)
            elif card.rarity == Rarity.EPIC:
                price = random.randint(100, 1000)
            else:
                price = 1
            self.card_prices[card.name] = float(price)
            self.price_history[card.name] = [float(price)]

    def get_price(self, card_name):
        return max(1, int(self.card_prices.get(card_name, 1)))

    def on_pack_opened(self):
        for name in self.card_prices:
            self.card_prices[name] *= 0.99
        self._record_prices()

    def on_card_bought(self, card_name):
        if card_name in self.card_prices:
            self.card_prices[card_name] *= 1.01
            self._record_price(card_name)

    def on_card_sold(self, card_name):
        if card_name in self.card_prices:
            self.card_prices[card_name] *= 0.99
            self._record_price(card_name)

    def check_monopoly(self, card_name, player_has, npc_inventories):
        if not player_has:
            return
        for inv in npc_inventories:
            if any(c.name == card_name for c in inv):
                return
        self.card_prices[card_name] *= 10.0
        self._record_price(card_name)

    def apply_influencer(self, card_name, multiplier):
        multiplier = max(1.5, min(6.0, multiplier))
        if card_name in self.card_prices:
            self.card_prices[card_name] *= multiplier
            self._record_price(card_name)

    def apply_net_price_changes(self, changes):
        """
        Apply aggregated percentage changes to card prices.
        changes: dict {card_name: net_percentage}
        e.g. "Dragon": 0.05 means +5%
        """
        for name, pct in changes.items():
            if name in self.card_prices:
                self.card_prices[name] *= (1.0 + pct)
                self.card_prices[name] = max(1.0, self.card_prices[name])
                self._record_price(name)

    def calculate_tournament_changes(self, league_data, winning_deck, losing_decks):
        """
        Calculate price changes for a tournament but do NOT apply them.
        Returns a dict {card_name: percentage_change}
        """
        changes = {}
        if not league_data:
            return changes
            
        raise_pcts = league_data.get("raise", {})
        lower_pcts = league_data.get("lower", {})

        # Apply Raise to Winning Deck
        if raise_pcts:
            winning_names = {c.name for c in winning_deck}
            for name in winning_names:
                card = next((c for c in ALL_CARDS if c.name == name), None)
                if not card:
                    continue
                rarity_key = card.rarity.name.lower()
                pct = raise_pcts.get(rarity_key, 0)
                if pct:
                    changes[name] = changes.get(name, 0.0) + pct

        # Apply Lower to Losing Decks (Non-Top-8)
        if lower_pcts:
            losing_names = set()
            for dl in losing_decks:
                for c in dl:
                    losing_names.add(c.name)
            
            for name in losing_names:
                card = next((c for c in ALL_CARDS if c.name == name), None)
                if not card:
                    continue
                rarity_key = card.rarity.name.lower()
                pct = lower_pcts.get(rarity_key, 0)
                if pct:
                    changes[name] = changes.get(name, 0.0) + pct
                    
        return changes

    def get_pump_cost(self, card_name):
        """Cost in coins to pump (raise) a card's price by ~15%."""
        return max(2, int(self.get_price(card_name) * 0.20))

    def get_dump_cost(self, card_name):
        """Cost in coins to dump (lower) a card's price by ~15%."""
        return max(2, int(self.get_price(card_name) * 0.15))

    def pump_price(self, card_name):
        """Raise a card's market price by ~15%."""
        if card_name in self.card_prices:
            self.card_prices[card_name] *= 1.15
            self._record_price(card_name)

    def dump_price(self, card_name):
        """Lower a card's market price by ~15% (floor: 1g)."""
        if card_name in self.card_prices:
            self.card_prices[card_name] = max(1.0, self.card_prices[card_name] * 0.85)
            self._record_price(card_name)

    def on_tournament_won(self, league_data, winning_deck, losing_decks):
        # Legacy wrapper if needed, or remove
        changes = self.calculate_tournament_changes(league_data, winning_deck, losing_decks)
        self.apply_net_price_changes(changes)

    def _record_price(self, card_name):
        if card_name not in self.price_history:
            self.price_history[card_name] = []
        self.price_history[card_name].append(self.card_prices[card_name])
        if len(self.price_history[card_name]) > 50:
            self.price_history[card_name] = self.price_history[card_name][-50:]

    def _record_prices(self):
        for name in self.card_prices:
            self._record_price(name)
