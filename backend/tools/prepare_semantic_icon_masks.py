"""Rebuild prototype masks from a locally staged, trusted Tabler revision."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile

from PIL import Image


REVISION = "e8fcec66034d15fa893d4d3c740e584f8518ed44"
UPSTREAM = f"https://raw.githubusercontent.com/tabler/tabler-icons/{REVISION}"
DEST = Path(__file__).resolve().parents[1] / "assets" / "semantic_icons"
ROLES = {
    "data_store": "database", "compute": "cpu", "client": "device-desktop",
    "network": "network", "document": "file-text", "table": "table",
    "process": "settings", "time": "clock", "measure": "gauge",
    "experiment": "flask", "energy": "bolt", "decision": "git-branch",
}


def prepare(source_dir, chrome, size=28):
    destination = DEST if size == 28 else DEST.with_name("semantic_icons_large")
    sources = {role: (source_dir / f"{name}.svg").read_bytes() for role, name in ROLES.items()}
    data = {role: base64.b64encode(svg).decode("ascii") for role, svg in sources.items()}
    page = """<!doctype html><pre id="result"></pre><script>
    Promise.all(Object.entries(%s).map(async ([role, svg]) => {
        const image = new Image();
        image.src = 'data:image/svg+xml;base64,' + svg;
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = %d;
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        return [role, canvas.toDataURL().split(',')[1]];
    })).then(icons => document.getElementById('result').textContent =
        JSON.stringify(Object.fromEntries(icons)));
    </script>""" % (json.dumps(data), max(112, size * 2))
    with tempfile.TemporaryDirectory(prefix="tabler-mask-") as tmp:
        html = Path(tmp) / "icons.html"
        html.write_text(page, encoding="utf-8")
        output = subprocess.run(
            [str(chrome), "--headless", "--disable-gpu", "--no-first-run",
             "--disable-background-networking", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND",
             f"--user-data-dir={Path(tmp) / 'profile'}", "--dump-dom",
             "--virtual-time-budget=5000", html.as_uri()],
            check=True, capture_output=True, text=True, timeout=45,
        )
        match = re.search(r'<pre id="result">(.+?)</pre>', output.stdout)
        if not match:
            raise RuntimeError("Chromium did not finish rasterizing the local SVG files")
        rasters = json.loads(match[1])
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "LICENSE").write_bytes((source_dir / "LICENSE").read_bytes())
    entries = {}
    for role, name in ROLES.items():
        with Image.open(io.BytesIO(base64.b64decode(rasters[role]))) as image:
            mask = image.convert("RGBA").getchannel("A").resize((size, size), Image.Resampling.LANCZOS)
        assert mask.getextrema() == (0, 255), role
        target = destination / f"{role}.png"
        mask.save(target, optimize=True)
        entries[role] = {
            "file": target.name,
            "source": f"{UPSTREAM}/icons/outline/{name}.svg",
            "svg_sha256": hashlib.sha256(sources[role]).hexdigest(),
            "mask_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        }
    manifest = {
        "upstream": "https://github.com/tabler/tabler-icons",
        "tag": "v3.34.1", "revision": REVISION, "license": "MIT",
        "license_source": f"{UPSTREAM}/LICENSE",
        "conversion": f"Local Chromium canvas at {max(112, size * 2)}px, Pillow LANCZOS to {size}px alpha masks",
        "icons": entries,
    }
    (destination / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Directory with pinned role SVGs and matching LICENSE")
    parser.add_argument("chrome", type=Path, help="Path to installed Chrome or Chromium")
    parser.add_argument("--size", type=int, choices=(28, 96), default=28)
    args = parser.parse_args()
    prepare(args.source_dir, args.chrome, args.size)
