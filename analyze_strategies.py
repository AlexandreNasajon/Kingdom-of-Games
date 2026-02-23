import os
import re
from collections import Counter, defaultdict
from datetime import datetime

LOG_DIR = "logs"

def classify(stats):
    plays = stats["Play"]
    attacks = stats["Attack"]
    defends = stats["Defend"]
    passes = stats["Pass"]
    attaches = stats["Attach"]
    total = max(1, plays + attacks + defends + passes + attaches)
    atk_ratio = attacks / total
    def_ratio = defends / total
    pass_ratio = passes / total
    if atk_ratio >= 0.4 and pass_ratio < 0.3:
        return "Aggro"
    if def_ratio >= 0.2 or pass_ratio >= 0.45:
        return "Control"
    return "Midrange"

def scan_log(path):
    per_player = {
        0: Counter({"Play":0,"Attack":0,"Defend":0,"Ability":0,"Attach":0,"Pass":0}),
        1: Counter({"Play":0,"Attack":0,"Defend":0,"Ability":0,"Attach":0,"Pass":0}),
    }
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\[Step\s+\d+\]\s+P(\d)\s", line)
                if m:
                    pi = int(m.group(1))
                    if "Play " in line:
                        per_player[pi]["Play"] += 1
                    elif "Attack with" in line:
                        per_player[pi]["Attack"] += 1
                    elif "Defend with" in line:
                        per_player[pi]["Defend"] += 1
                    elif "Ability:" in line:
                        per_player[pi]["Ability"] += 1
                    elif "Attach " in line:
                        per_player[pi]["Attach"] += 1
                    elif "End " in line:
                        per_player[pi]["Pass"] += 1
        return per_player
    except Exception:
        return None

def main():
    files = [os.path.join(LOG_DIR, fn) for fn in os.listdir(LOG_DIR) if fn.endswith(".txt")]
    report = []
    summary = Counter()
    for p in sorted(files):
        stats = scan_log(p)
        if not stats:
            continue
        cls0 = classify(stats[0])
        cls1 = classify(stats[1])
        report.append((p, stats, {0: cls0, 1: cls1}))
        summary[cls0] += 1
        summary[cls1] += 1
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(LOG_DIR, f"strategy_summary_{ts}.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("Strategy Summary\n")
        f.write("=================\n")
        for p, stats, cls in report:
            f.write(f"{os.path.basename(p)}\n")
            f.write(f"  P0: {cls[0]} | {dict(stats[0])}\n")
            f.write(f"  P1: {cls[1]} | {dict(stats[1])}\n")
        f.write("\nTotals:\n")
        for k, v in summary.items():
            f.write(f"  {k}: {v}\n")
    print(out)

if __name__ == "__main__":
    main()

