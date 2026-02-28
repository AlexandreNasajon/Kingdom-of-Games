LEAGUES = {
    "Bronze": {
        "fee": 10,
        "players": 8,
        "prize": 100,
        "raise": {"common": 0.50, "rare": 0.40, "epic": 0.10},
        "lower": {"common": -0.05, "rare": -0.04, "epic": -0.01},
    },
    "Silver": {
        "fee": 20,
        "players": 8,
        "prize": 200,
        "raise": {"common": 1.00, "rare": 0.80, "epic": 0.20},
        "lower": {"common": -0.10, "rare": -0.08, "epic": -0.02},
    },
    "Gold": {
        "fee": 50,
        "players": 16,
        "prize": 1000,
        "raise": {"common": 2.00, "rare": 1.60, "epic": 0.40},
        "lower": {"common": -0.20, "rare": -0.16, "epic": -0.04},
    },
    "Platinum": {
        "fee": 100,
        "players": 16,
        "prize": 2000,
        "raise": {"common": 5.00, "rare": 4.00, "epic": 1.00},
        "lower": {"common": -0.50, "rare": -0.40, "epic": -0.10},
    },
    "Diamond": {
        "fee": 200,
        "players": 32,
        "prize": 8000,
        "raise": {"common": 10.00, "rare": 8.00, "epic": 2.00},
        "lower": {"common": -1.00, "rare": -0.80, "epic": -0.20},
    },
    "Kingdom Crown": {
        "fee": 10000,
        "players": 64,
        "prize": 0,
        "raise": None,
        "lower": None,
    },
    "Grand Finale": {
        "fee": 100000,
        "players": 64,
        "prize": 0,
        "raise": None,
        "lower": None,
    },
}

LEAGUE_ORDER = ["Bronze", "Silver", "Gold", "Platinum", "Diamond", "Kingdom Crown", "Grand Finale"]

PRIZE_DISTRIBUTION = {1: 0.60, 2: 0.30, 3: 0.10}


def get_league(name):
    return LEAGUES.get(name)


def get_next_league(current):
    try:
        idx = LEAGUE_ORDER.index(current)
        if idx + 1 < len(LEAGUE_ORDER):
            return LEAGUE_ORDER[idx + 1]
    except ValueError:
        pass
    return None


def calculate_prize(league_name, placement):
    league = LEAGUES.get(league_name)
    if not league:
        return 0
    total_pool = league["fee"] * league["players"]
    share = PRIZE_DISTRIBUTION.get(placement, 0)
    return int(total_pool * share)
