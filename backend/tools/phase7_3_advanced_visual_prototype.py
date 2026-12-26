"""Compare the stable renderer and both offline semantic slide prototypes."""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter_ns
import tracemalloc
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageOps, __version__ as pillow_version

import phase7_2_semantic_visual_prototype as previous
from functions.image import get_image_function as stable
from functions.image.advanced_semantic_visual import NATIVE_LAYOUTS, compose_panel
from functions.image.semantic_visual import ASSETS, PRESENTER, icon_mask
from slide_utils import load_slide_fonts


VARIANTS = ("baseline", "phase7_2", "phase7_3")
ROOT = previous.ROOT


def advanced(kind, roles):
    return {"version": 3, "kind": kind, "roles": roles}


def fixtures():
    cases = []
    for key, options, spec in previous.fixtures():
        candidate = None
        if spec and spec["kind"] == "icons":
            kind = NATIVE_LAYOUTS[options["layout_type"]]
            labels = options.get("diagram_nodes") or [v for row in options["table_rows"][1:] for v in row]
            # Repeated labels in the relationship fixtures identify the same entity.
            roles = {labels[item["index"]]: item["role"] for item in spec["attachments"]}
            if kind == "relationship":
                labels = [label for i, label in enumerate(labels) if i % 3 != 1]
            candidate = advanced(kind, [roles.get(label) for label in labels])
        cases.append((key, options, spec, candidate))

    def add(key, title, bullets, old, new, **opts):
        cases.append((key, dict(title=title, category="KEY_CONCEPTS", bullets=bullets, **opts), old, new))

    add("15_comparison", "Batch and stream processing",
        ["Choose by latency needs and whether work arrives in finite batches."],
        None, advanced("comparison", ["table", "time"]), layout_type="comparison_table",
        table_rows=[["Batch processing", "Stream processing"],
                    ["Processes bounded batches", "Processes incoming events"],
                    ["Typically scheduled", "Typically runs continuously"]])
    add("16_concept", "An irrigation control system",
        ["The controller uses moisture readings to decide when to open a valve.",
         "The timer can constrain the watering schedule."],
        previous.icons((1, "measure"), (3, "time")),
        advanced("concept", ["compute", "measure", "box", "time"]), layout_type="concept_map",
        diagram_nodes=["Irrigation controller", "Soil moisture sensor", "Water valve", "Schedule timer"])
    add("17_unseen_process", "Library request lifecycle",
        ["Confirm availability before allocating a copy.", "The expiry date limits the pickup window."],
        previous.icons((0, "document"), (1, "decision"), (3, "time")),
        advanced("process", ["document", "decision", "data_store", "time"]), layout_type="flowchart",
        diagram_nodes=["Submit request", "Check availability", "Reserve copy", "Set pickup window"])
    return cases


def render(options, old, new, variant, snapshot=False):
    if variant != "phase7_3" or new is None:
        return previous.render(options, old if variant != "baseline" else None, snapshot)
    prepared = None
    original_grid, original_geometry = stable._grid, stable._diagram_geometry

    def geometry(kind, count, zone):
        nonlocal prepared
        l, t, r, b = zone
        prepared = compose_panel(options, new, (l - 14, t - 40, r + 14, b + 12))
        return ([], []) if prepared is not None else original_geometry(kind, count, zone)

    def grid(zone, count, columns):
        nonlocal prepared
        if zone == stable.TOP_HERO and count == columns == 2 and options.get("table_rows"):
            prepared = compose_panel(options, new, zone)
            if prepared is not None:
                return iter(())
        return original_grid(zone, count, columns)

    def apply_panel(canvas, _slide, _spec):
        if prepared is None:
            return {}
        tile, info = prepared
        x, y, _, _ = info["boxes"][0]
        start = perf_counter_ns()
        canvas.paste(tile, (x, y))
        info["panel_paste_ns"] = perf_counter_ns() - start
        return info

    # These hooks live only in the single-threaded offline harness.
    with (
        patch.object(previous, "compose_visual", new=apply_panel),
        patch.object(stable, "_diagram_geometry", new=geometry),
        patch.object(stable, "_grid", new=grid),
    ):
        return previous.render(options, new, snapshot)


def expected_edges(options, spec):
    kind = spec["kind"]
    if kind == "relationship":
        return [(source, target, True, label) for source, label, target in options["table_rows"][1:]]
    labels = options.get("diagram_nodes") or []
    if kind == "process":
        return [(a, b, True, "") for a, b in zip(labels, labels[1:])]
    if kind == "concept":
        return [(labels[0], leaf, False, "") for leaf in labels[1:]]
    return []


def generate(cases, out):
    observations = {}
    with Image.open(ROOT / "backend/characters/Sophia.png") as avatar:
        presenter = ImageOps.fit(avatar.convert("RGB"), (250, 220))
    for key, options, old, new in cases:
        samples = {variant: render(options, old, new, variant, snapshot=True) for variant in VARIANTS}
        baseline, before, _ = samples["baseline"]
        phase2, _, _ = samples["phase7_2"]
        latest, after, info = samples["phase7_3"]
        original = ROOT / "temp" / "phase7_2" / f"{key}_prototype.jpg"
        if original.is_file():
            assert phase2 == original.read_bytes(), key
        assert before.size == after.size == (1280, 720), key
        l, t, r, b = PRESENTER
        diff = ImageChops.difference(before, after)
        assert diff.crop((l, t, r + 1, b + 1)).getbbox() is None, key
        if new:
            assert info.get("boxes") and diff.getbbox(), key
            edges = [(e["source"], e["target"], e["directed"], e["label"]) for e in info["edges"]]
            assert edges == expected_edges(options, new), (key, edges)
            for region in info["boxes"]:
                ImageDraw.Draw(diff).rectangle(region, fill=(0, 0, 0))
            assert diff.getbbox() is None, key
            if options.get("reference_image"):
                x, y, right, bottom = stable.RIGHT_TOP
                with Image.open(options["reference_image"]) as source:
                    ref = ImageOps.contain(source.convert("RGB"), (right-x-12, bottom-y-12))
                ix, iy = (x+right-ref.width)//2, (y+bottom-ref.height)//2
                assert after.crop((ix, iy, ix+ref.width, iy+ref.height)).tobytes() == ref.tobytes(), key
        elif old:
            assert latest == phase2, key
        else:
            assert latest == baseline, key
        for variant, (data, raw, _) in samples.items():
            (out / f"{key}_{variant}.jpg").write_bytes(data)
            if key in ("01_web", "07_matrix", "10_dense", "11_reference", "13_reference_photo", "15_comparison", "16_concept"):
                raw.paste(presenter, (968, 438))
                raw.save(out / f"{key}_{variant}_presenter.jpg", quality=95)
        observations[key] = info

    _, options, old, new = cases[0]
    baseline = render(options, old, None, "baseline")[0]
    malformed = [dict(new, roles=["../../file.svg"] * 4), dict(new, version=True), dict(new, roles=[]),
                 dict(new, kind="comparison")]
    for invalid in malformed:
        assert render(options, old, invalid, "phase7_3")[0] == baseline
    with patch("functions.image.advanced_semantic_visual.icon_mask", new=lambda *args: None):
        assert render(options, old, new, "phase7_3")[0] == baseline
    dense = dict(options, table_rows=[["Source", "Relation", "Target"], ["Source", "W" * 90, "Target"]])
    assert render(dense, old, advanced("relationship", ["client", "compute"]), "phase7_3")[0] == render(dense, old, None, "baseline")[0]
    crowded = dict(options, layout_type="flowchart", table_rows=[], code_snippet="total += delta",
                   diagram_nodes=["Read delta", "Check units", "Update total", "Save result"])
    assert render(crowded, None, advanced("process", ["document", "measure", "compute", "data_store"]),
                  "phase7_3")[0] == render(crowded, None, None, "baseline")[0]
    return observations


def sheets(cases, out):
    _, font, _, _ = load_slide_fonts()
    for offset in range(0, len(cases), 2):
        selected = cases[offset:offset + 2]
        sheet = Image.new("RGB", (3840, 756 * len(selected)), (15, 23, 42))
        draw = ImageDraw.Draw(sheet)
        for row, (key, options, _, _) in enumerate(selected):
            for col, variant in enumerate(VARIANTS):
                x, y = 1280 * col, 756 * row
                draw.text((x + 16, y + 6), f"{variant} | {options['title']}", font=font, fill="white")
                with Image.open(out / f"{key}_{variant}.jpg") as img:
                    sheet.paste(img, (x, y + 36))
        sheet.save(out / f"contact_sheet_{offset // 2 + 1:02}.jpg", quality=93)


def benchmark(cases):
    results = {}
    for mode, rounds in (("cold", 6), ("warm", 18)):
        rows = []
        if mode == "warm":
            for _, opts, old, new in cases:
                for variant in VARIANTS:
                    render(opts, old, new, variant)
        for step in range(rounds):
            order = VARIANTS[step % 3:] + VARIANTS[:step % 3]
            for key, opts, old, new in cases:
                row = {"fixture": key}
                for variant in order:
                    if mode == "cold":
                        previous.clear_caches()
                    start = perf_counter_ns()
                    _, _, info = render(opts, old, new, variant)
                    row[variant] = {"render_ns": perf_counter_ns() - start, **info}
                rows.append(row)
        stats = {}
        for key, group in [("all", rows)] + [(key, [r for r in rows if r["fixture"] == key]) for key, *_ in cases]:
            stats[key] = {v: previous.stats([r[v]["render_ns"] for r in group]) for v in VARIANTS}
            stats[key]["phase7_3_minus_phase7_2"] = previous.stats(
                [r["phase7_3"]["render_ns"] - r["phase7_2"]["render_ns"] for r in group])
        for v in VARIANTS[1:]:
            for metric in ("compose_ns", "panel_ns", "panel_paste_ns", "icon_load_ns", "icon_paste_ns"):
                numbers = [r[v][metric] for r in rows if r[v].get(metric)]
                if numbers:
                    stats[f"{v}_{metric}"] = previous.stats(numbers)
        results[mode] = {"stats": stats, "raw": rows}
    return results


def memory(cases, variant):
    tracemalloc.start()
    for _ in range(4):
        for _, opts, old, new in cases:
            render(opts, old, new, variant)
    return {"python_peak_bytes": tracemalloc.get_traced_memory()[1],
            "working_set_peak_bytes": previous.peak_working_set()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "temp" / "phase7_3")
    parser.add_argument("--memory", choices=VARIANTS)
    parser.add_argument("--samples-only", action="store_true")
    args = parser.parse_args()
    cases = fixtures()
    if args.memory:
        print(json.dumps(memory(cases, args.memory)))
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        observations = generate(cases, args.out)
        sheets(cases, args.out)
        results = {"host": platform.platform(), "python": platform.python_version(), "pillow": pillow_version,
                   "observations": observations,
                   "asset_bytes": {p.name: sum(f.stat().st_size for f in p.iterdir() if f.is_file())
                                   for p in (ASSETS, ASSETS.with_name("semantic_icons_large"))}}
        path = args.out / "results.json"
        path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        if not args.samples_only:
            results["benchmarks"] = benchmark(cases)
            path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
            results["memory"] = {v: json.loads(subprocess.check_output(
                [sys.executable, __file__, "--memory", v], text=True, timeout=150)) for v in VARIANTS}
            path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"{len(cases)} three-way fixture comparisons in {args.out}")
