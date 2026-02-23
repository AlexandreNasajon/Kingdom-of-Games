# KINGDOM OF GAMES: Cards & Coins - RULES

**For 2 Players**

## Content
*   **Deck**: 30 to 60 cards per player.
*   **Reserve**: 10 cards per player.
*   **Tokens**:
    *   Coin Tokens
    *   Power Tokens (+1 ATK / +1 DEF)
    *   Weak Tokens (-1 ATK / -1 DEF)

## Objective
Reduce the opponent's Life Points (LP) to zero.
*   **Deck Out Rule**: If a player must draw a card but has none in their deck, they lose the game.

## Standard Game

### Deck Building
*   Each player chooses a faction.
*   Construct a Deck of 30 cards and a Reserve of 10 cards.
*   **Limit**: Maximum of 3 copies of each card (Deck + Reserve combined).
*   **Unique Cards**: Only 1 copy allowed total (Deck + Reserve).

### Match Setup
*   Each player starts with **30 Life Points**.
*   **Starting Hand**:
    *   First Player: Draws 5 cards.
    *   Second Player: Draws 6 cards.

## Turn Structure

1.  **Collect Phase**
    *   Receive **2 Coins**.
    *   **Draw 1 Card**.
    *   **Harvest Effects**: After normal collection, the player activates their Harvest effects in any order they choose.

2.  **Develop Phase**
    *   Play cards from hand by paying their Cost in coins.

3.  **Activate Phase**
    *   Activate allied units: **Attack**, **Defend**, or use **Ability**.
    *   **Summoning Sickness**: Units cannot be attack or activate an ability in the turn they are deployed (entered play), unless they have **Dash**. However, never forget that a unit may defend in the same turn it is deployed.

4.  **End Phase**
    *   End of the turn. Triggers **Closure** effects.

## Actions

### Attack
*   Choose an enemy unit or the opponent directly as the target.
*   **Defenders**: If the enemy has Defending units, they must be destroyed before attacking non-defenders or the opponent directly.
*   **Combat Resolution** (Compare Attacker's ATK vs Target's DEF):
    *   **Equal (ATK == DEF)**: Both units are destroyed (unless **Tenacity**).
    *   **ATK > DEF**: Defender is destroyed. (See **Overrun** for excess damage).
    *   **ATK < DEF**: Attacker is destroyed. The Target's DEF is temporarily reduced by the Attacker's ATK until the end of the turn.

### Defend
*   Defending units protect the player and non-defending units.
*   If a player has one or more Defenders, they cannot be attacked directly, and their non-defending units cannot be targeted.

### Ability
*   Activating a unit's ability counts as an activation.
*   A unit that uses an ability cannot attack or defend in the same turn.

## Cards

### Types
*   **Units**: Stay on the field. Can attack, defend, and use abilities.
    *   Attributes: Subtype, Attack, Defense.
*   **Supports**: Perform an effect and are immediately discarded (sent to Graveyard).
*   **Relics**: Stay on the field. Can use abilities or provide passive effects.
    *   **Equips**: A subtype of Relic that attaches to a unit.
        *   If the unit is destroyed, the Relic remains on the field.
        *   Can be attached to a unit during the **Activate Phase**.

### General Attributes
*   Name, Cost (Coins), Type, Text, Rarity.

### Zones
*   **Deck**: 30-60 cards.
*   **Graveyard**: Destroyed and discarded cards go here.
*   **Reserve**: 10 cards. Face down, but can be inspected by the owner at any time.
*   **Oblivion**: Removed/Erased cards go here (Removed from game).
*   **Field**:
    *   Units Zone
    *   Relics Zone

## Aesthetics
*   Theme: **Fantastic Monsters**.

## Effects

### Activation Types
*   **Main Activations**:
    *   **Attack**: Triggers when this unit attacks.
    *   **Defend**: Triggers when this unit becomes a defender.
    *   **Ability**: Manually activated effect.
*   **Special Activations**:
    *   **Grudge**: Can be activated if this card is in your Graveyard.
    *   **Rush**: Can be activated if this card is in your Hand.

### Trigger Effects
*   **Survivor**: Triggers if this unit survives a battle.
*   **Loot**: Triggers if this unit deals combat damage to an opponent.
*   **Enter**: Triggers when this unit is deployed.
*   **Death**: Triggers if this unit is destroyed.
*   **Harvest**: Triggers at the **Collect Phase**.
*   **Closure**: Triggers at the **End of Turn**.

### Status Effects
*   **Paralyze**:
    *   Paralyzed units **cannot be activated**.
    *   If they are defending, they **stop defending** immediately.
    *   *Cure*: Each paralyzed unit is cured at the **end of their controller's turn**.
*   **Poison**:
    *   Poisoned units get **1 Weak Token** at the **end of each turn**.
*   **Burn**:
    *   Burned units get **2 Weak Tokens** at the **Collect Phase** of their controller.

### Passive Effects
*   **Fly**:
    *   Can ignore Defenders without Fly.
    *   Cannot be attacked by enemies without Fly (unless the flyer is Defending).
*   **Overrun**:
    *   Excess combat damage dealt to a unit is dealt to the opponent.
*   **Tenacity**:
    *   This unit is **not destroyed** in a tie (ATK == DEF).
*   **Dash**:
    *   This unit can be activated the turn it enters play.

### Keywords
*   **Dig N**: Send the top N cards of your deck to your Graveyard.
*   **Erase**: Send target from field to **Oblivion** zone.
*   **Destroy**: Send target from field to **Graveyard**.

## Glossary
*   **Power Token**: Grants +1 ATK and +1 DEF.
*   **Weak Token**: Grants -1 ATK and -1 DEF.

## Examples

**Yellow Sunbird**
*   Type: Unit | Subtype: Bird | Rarity: Common
*   Cost: 1
*   Stats: 1 ATK / 1 DEF
*   Effect: **Fly**, **Enter** - Draw 1 card.

**Luck**
*   Type: Support | Subtype: Null | Rarity: Common
*   Cost: 0
*   Effect: Gain 1 coin.

**Metal Wings**
*   Type: Relic | Subtype: Equip | Rarity: Common
*   Cost: 1
*   Effect: Equipped unit has **Fly** and gains +1 ATK / +1 DEF.
