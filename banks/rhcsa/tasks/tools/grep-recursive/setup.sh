#!/usr/bin/env bash
mkdir -p /usr/share/doc/lab "/etc/$P_WORD/conf.d" "/etc/$P_WORD/sites/default"
python3 - "$P_WORD" "$P_KEY" "$P_NEEDLE" <<'PY'
import random, sys
word, key, needle = sys.argv[1:4]
rnd = random.Random(word + key)
variants = [key, key.upper(), key.capitalize(), key[:2].upper() + key[2:]]
lines = []
for i in range(120):
    r = i % 9
    if r == 0:
        lines.append(f"{rnd.choice(variants)} {rnd.randint(1, 900)}")
    elif r == 3:
        lines.append(f"    {key} {i}            # indented: does not start with it")
    elif r == 5:
        lines.append(f"#{key} {i}")
    elif r == 7:
        lines.append(f"no{key} = {i}")
    else:
        lines.append(f"option{i} = value{rnd.randint(1, 99)}")
open(f"/usr/share/doc/lab/{word}-app.conf", "w").write("\n".join(lines) + "\n")
files = {
    f"/etc/{word}/main.conf": [f"{needle}_host = db1", "port = 5432", f"# {needle.upper()} settings"],
    f"/etc/{word}/conf.d/10-pool.conf": ["size = 10", f"use_{needle} = yes"],
    f"/etc/{word}/conf.d/20-log.conf": ["level = info"],
    f"/etc/{word}/sites/default/site.conf": [f"{needle} = primary", f"fallback_{needle} = secondary", "name = default"],
}
for path, content in files.items():
    open(path, "w").write("\n".join(content) + "\n")
PY
