import csv
import collections

effects = []
with open('CARTAS.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        effects.append(row['Effect'])

unique_effects = sorted(list(set(effects)))
print(f"Total Unique Effects: {len(unique_effects)}")
for e in unique_effects:
    print(e)
