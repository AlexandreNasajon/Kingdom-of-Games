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
