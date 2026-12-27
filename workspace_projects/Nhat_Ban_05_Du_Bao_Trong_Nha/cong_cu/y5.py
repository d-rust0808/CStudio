"""y5.py <file or ids>: what each scene has to say, to hold against its picture."""
import json, re, sys
from pathlib import Path
F = Path(__file__).parent.parent
text = " ".join(Path(a).read_text(encoding="utf-8") if Path(a).is_file() else a for a in sys.argv[1:])
ids = re.findall(r"c\d_\d\d_\d", text)
for t in json.loads((F / "tips.json").read_text(encoding="utf-8"))["tips"]:
    for n, k in enumerate(t.get("takes", []), 1):
        if f"{t['id']}_{n}" in ids:
            print(f"{t['id']}_{n} | {k.get('on')} | {k.get('shows')} | BEFORE {k.get('before')} | {k['prompt'].split('ONE single')[0][:230]}\n")
