#!/usr/bin/env python3
"""Claude Code durum satırı: rate_limits'i ~/.claude/usage-limits.json'a kaydeder ve kısa satır basar."""
import json, os, sys, time

d = json.load(sys.stdin)
rl = d.get("rate_limits") or {}
cache = os.path.expanduser("~/.claude/usage-limits.json")
if rl:
    rl["updated_at"] = int(time.time())
    tmp = cache + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rl, f)
    os.replace(tmp, cache)

parts = [(d.get("model") or {}).get("display_name", "")]
for key, label in (("five_hour", "5s"), ("seven_day", "7g")):
    w = rl.get(key)
    if w and w.get("used_percentage") is not None:
        mins = max(0, int(w.get("resets_at", 0) - time.time()) // 60)
        reset = f"{mins // 60}s{mins % 60:02d}d" if mins < 1440 else f"{mins // 1440}g"
        parts.append(f"{label} %{w['used_percentage']:.0f} (↻{reset})")
print(" · ".join(p for p in parts if p))
