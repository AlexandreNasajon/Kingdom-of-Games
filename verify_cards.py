from deck_builder import CardLibrary

CardLibrary._cards.clear()
CardLibrary._by_name.clear()
CardLibrary.load()
cards = CardLibrary.get_all_cards()
print(len(cards))
print(sorted([c.name for c in cards])[:25])
