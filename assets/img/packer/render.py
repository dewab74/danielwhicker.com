"""Renders the .mmd files to light and dark SVGs with mermaid-cli. Run from this folder.

Set BROWSER to a Chrome binary if mermaid-cli has not downloaded its own.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "homelab"))
from proxmox import THEMES  # noqa: E402

for chart in sys.argv[1:] or ("flow", "decision"):
    source = Path(f"{chart}.mmd").read_text()
    # A "%% padding: N" line in the chart sets the gap between blocks.
    pad = re.search(r"^%% padding: (\d+)", source, re.M)
    for name, c in THEMES.items():
        with tempfile.TemporaryDirectory() as tmp:
            mmd, cfg, svg = Path(tmp, "c.mmd"), Path(tmp, "c.json"), Path(tmp, "c.svg")
            mmd.write_text(re.sub(r"@(\w+)@", lambda m: c[m.group(1)], source))
            cfg.write_text(json.dumps({
                "theme": "base",
                "htmlLabels": False,
                "fontFamily": "Helvetica, Arial, sans-serif",
                "block": {"padding": int(pad.group(1)) if pad else 32},
                "themeCSS": "rect, polygon, path { filter: none !important; } rect.label-container { rx: 8px; ry: 8px; }",
                "flowchart": {"htmlLabels": False, "wrappingWidth": 320, "nodeSpacing": 30, "rankSpacing": 26, "padding": 10},
                "themeVariables": {"lineColor": c["line"], "textColor": c["text"],
                                   "primaryTextColor": c["text"], "edgeLabelBackground": c["panel"],
                                   "fontSize": "15px"},
            }))
            extra = []
            if os.environ.get("BROWSER"):
                pup = Path(tmp, "p.json")
                pup.write_text(json.dumps({"executablePath": os.environ["BROWSER"]}))
                extra = ["-p", pup]
            subprocess.run(["mmdc", "-q", "-i", mmd, "-o", svg, "-c", cfg, "-b", "transparent",
                            "-I", f"{chart}-{name}", *extra], check=True)
            out = svg.read_text()
        # An <img> needs a real size, and the site stretches it to the 720px column,
        # so pad the viewBox to that width to keep the chart at its natural size.
        box = re.search(r'viewBox="(\S+) (\S+) (\S+) (\S+)"', out)
        x, y, w, h = map(float, box.groups())
        wide, h = max(720, round(w)), round(h)
        out = out.replace(box.group(0), f'viewBox="{x - (wide - w) / 2} {y} {wide} {h}"', 1)
        out = out.replace('width="100%"', f'width="{wide}" height="{h}"', 1)
        out = re.sub(r'max-width: [\d.]+px;', f'max-width: {wide}px;', out, count=1)
        w = wide
        Path(f"{chart}-{name}.svg").write_text(out.rstrip("\n") + "\n")
        print(chart, name, w, h)
