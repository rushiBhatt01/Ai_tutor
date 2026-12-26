"""Run offline Phase 7.2 fixtures and matched baseline/prototype benchmarks."""

import argparse
from collections import Counter
import io
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns
import tracemalloc
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageOps, __version__ as pillow_version

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from functions.image.get_image_function import RIGHT_TOP, SlideCanvasRenderer
from functions.image.semantic_visual import PRESENTER, baseline_labels, compose_visual, icon_mask, icon_registry
from slide_utils import _fit_label, _smaller, load_slide_fonts


def icons(*pairs):
    return {
        "version": 1, "kind": "icons",
        "attachments": [{"slot": "node", "index": index, "role": role} for index, role in pairs],
    }


def fixtures():
    def slide(key, title, bullets, spec=None, **options):
        return key, dict(title=title, category="KEY_CONCEPTS", bullets=bullets, **options), spec

    relation_header = ["Source", "Relation", "Target"]
    cases = [
        slide("01_web", "Web application architecture", ["Requests travel from the browser to the app.", "The app queries the database."],
              icons((0, "client"), (2, "compute"), (5, "data_store")), layout_type="architecture_diagram",
              table_rows=[relation_header, ["Browser", "sends request to", "Application server"], ["Application server", "queries", "Database"]]),
        slide("02_cloud", "Cloud request path", ["A load balancer distributes incoming requests.", "Workers read objects from storage."],
              icons((0, "network"), (1, "compute"), (2, "data_store")), layout_type="flowchart",
              diagram_nodes=["Load balancer", "Worker pool", "Object storage"]),
        slide("03_database", "Database relationships", ["Each order refers to one customer.", "A customer can have multiple orders."],
              icons((0, "table"), (2, "table")), layout_type="architecture_diagram",
              table_rows=[relation_header, ["Orders table", "customer_id references", "Customers table"]]),
        slide("04_power_query", "Power Query transformation", ["Keep the required rows.", "Set Quantity to a whole number before loading."],
              icons((0, "document"), (1, "process"), (3, "table")), layout_type="flowchart",
              diagram_nodes=["Import CSV", "Filter rows", "Convert Quantity", "Load table"]),
    ]
    structures = [
        ("05_binary_search", "Binary search midpoint", ["Target: 0", "The midpoint is index 2. The target matches."],
         {"version": 1, "kind": "array", "items": ["-12", "-3", "0", "19", "31"], "focus": [2]}),
        ("06_array_operations", "Swap two array entries", ["Swap indices 1 and 4.", "All other indices keep their values."],
         {"version": 1, "kind": "array", "items": ["9", "0", "-2", "8", "6", "-1", "5", "2"], "focus": [1, 4]}),
        ("07_matrix", "Matrix A: addition by position", ["Add entries with the same row and column.", "A[2, 3] = -4 and B[2, 3] = 2, so C[2, 3] = -2."],
         {"version": 1, "kind": "matrix", "rows": [["1", "0", "-1"], ["-2", "3", "-4"], ["0", "2", "5"]],
          "row_labels": ["Row 1", "Row 2", "Row 3"], "column_labels": ["Column 1", "Column 2", "Column 3"], "focus": [[1, 2]]}),
    ]
    for key, title, bullets, spec in structures:
        cases.append(slide(key, title, bullets, spec, layout_type="concept_cards", diagram_nodes=baseline_labels(spec)))
    cases += [
        slide("08_science", "Heating experiment", ["Transfer energy to the sample.", "Compare the measured temperature with the initial reading."],
              icons((0, "experiment"), (1, "energy"), (2, "measure")), layout_type="flowchart",
              diagram_nodes=["Prepare sample", "Apply heat", "Measure temperature"]),
        slide("09_business", "Purchase approval workflow", ["Check the request against spending limits.", "Send the decision before the published deadline."],
              icons((0, "document"), (1, "decision"), (2, "time")), layout_type="flowchart",
              diagram_nodes=["Submit request", "Approve or decline", "Notify by deadline"]),
        slide("10_dense", "Signed accumulator with validation", ["Check units before adding signed values.",
              "Use a negative delta to decrease the running total.",
              "A zero delta preserves the previous total."],
              icons((0, "decision"), (1, "compute"), (2, "data_store")), layout_type="flowchart",
              diagram_nodes=["Verify units and acceptable input", "Update signed running total", "Persist result"],
              equation="total_next = total_prev + delta",
              code_snippet="def update(total, delta):\n    if delta == 0:\n        return total\n    return total + delta"),
        slide("11_reference", "Presenter asset preparation", ["Inspect the source portrait.", "Check crop and alignment before compositing."],
              icons((0, "document"), (1, "measure"), (2, "process")), layout_type="flowchart",
              diagram_nodes=["Load portrait", "Check alignment", "Composite frame"],
              reference_image="backend/characters/Benjamin.png"),
        slide("12_summary", "Visual design summary", ["Choose diagrams for relationships.", "Use charts for quantitative comparisons.",
              "Remove decoration that adds no meaning."], layout_type="summary_cards"),
    ]
    cached = "temp/phase4_2/optimized_verified/Cloud Computing.jpg"
    if (ROOT / cached).is_file():
        cases.append(slide("13_reference_photo", "Data center signal path", ["Trace the path from client to switch to server."],
                           icons((0, "client"), (1, "network"), (2, "compute")), layout_type="flowchart",
                           diagram_nodes=["Client device", "Network switch", "Rack server"], reference_image=cached))
    rectangular = {"version": 1, "kind": "matrix", "rows": [["0", "6", "-8"], ["3", "0", "4"]], "focus": [[0, 2]]}
    cases.append(slide("14_rectangular_matrix", "A 2 by 3 matrix", ["Two rows cross three columns."],
                       rectangular, layout_type="concept_cards", diagram_nodes=baseline_labels(rectangular)))
    for _, options, _ in cases:
        if options.get("reference_image"):
            options["reference_image"] = ROOT / options["reference_image"]
    return cases


def render(options, spec=None, snapshot=False):
    """Intercept only this offline render's JPEG sink, then use the same encoder."""
    sink = io.BytesIO()
    original_save = Image.Image.save
    info = {}
    raw = None

    def save(canvas, fp, *args, **kwargs):
        nonlocal info, raw
        if fp is sink:
            if spec is not None:
                start = perf_counter_ns()
                info = compose_visual(canvas, options, spec)
                info["compose_ns"] = perf_counter_ns() - start
            if snapshot:
                raw = canvas.copy()
        return original_save(canvas, fp, *args, **kwargs)

    if spec is None and not snapshot:
        SlideCanvasRenderer().render_slide(save_path=sink, **options)
    else:
        with patch.object(Image.Image, "save", save):
            SlideCanvasRenderer().render_slide(save_path=sink, **options)
    return sink.getvalue(), raw, info


def validate_and_save(cases, out):
    observations = {}
    for key, options, spec in cases:
        baseline, before, _ = render(options, snapshot=True)
        prototype, after, info = render(options, spec, snapshot=True)
        diff = ImageChops.difference(before, after)
        assert before.size == after.size == (1280, 720)
        x0, y0, x1, y1 = PRESENTER
        assert diff.crop((x0, y0, x1 + 1, y1 + 1)).getbbox() is None, key
        if spec:
            assert info["boxes"] and diff.getbbox(), key
            # Removing only the declared enhancement rectangles must explain every changed pixel.
            for x, y, right, bottom in info["boxes"]:
                ImageDraw.Draw(diff).rectangle((x, y, right, bottom), fill=(0, 0, 0))
            assert diff.getbbox() is None, key
        else:
            assert baseline == prototype, key
        if options.get("reference_image"):
            x, y, right, bottom = RIGHT_TOP
            with Image.open(options["reference_image"]) as source:
                expected = ImageOps.contain(source.convert("RGB"), (right - x - 12, bottom - y - 12))
            ix, iy = (x + right - expected.width) // 2, (y + bottom - expected.height) // 2
            assert after.crop((ix, iy, ix + expected.width, iy + expected.height)).tobytes() == expected.tobytes()
        (out / f"{key}_baseline.jpg").write_bytes(baseline)
        (out / f"{key}_prototype.jpg").write_bytes(prototype)
        observations[key] = {"applied": bool(info.get("boxes")), "icons": info.get("icons", []),
                             "bounds": info.get("boxes", [])}

    _, options, spec = cases[0]
    baseline, _, _ = render(options)
    invalid = [
        {"version": 2, "kind": "icons"},
        icons((0, "../../missing.svg")),
        icons((14, "network")),
        icons((0, "network"), (0, "client")),
        {"version": 1, "kind": "array", "items": ["-1", "0"], "focus": [True]},
        {"version": 1, "kind": "matrix", "rows": [["-1", "0"], ["1"]]},
        {"version": 1, "kind": "matrix", "rows": [["-1", "0"], ["1", "2"]], "focus": [[1, 2]]},
        {"version": 1, "kind": "array", "items": ["x" * 2000, "0"]},
    ]
    for item in invalid:
        assert render(options, item)[0] == baseline, item
    registry = icon_registry()
    with patch("functions.image.semantic_visual.ASSETS", out / "missing_assets"):
        icon_mask.cache_clear()
        with patch("functions.image.semantic_visual.icon_registry", return_value=registry):
            assert render(options, spec)[0] == baseline
    icon_mask.cache_clear()
    existing_mask = icon_mask
    with patch("functions.image.semantic_visual.icon_mask", side_effect=lambda role: None if role == "client" else existing_mask(role)):
        _, _, partial = render(options, spec)
        assert [icon["role"] for icon in partial["icons"]] == ["compute", "data_store"]

    _, options, spec = cases[4]
    inconsistent = dict(options, diagram_nodes=["unrelated", "baseline"])
    assert render(inconsistent, spec)[0] == render(inconsistent)[0]
    too_wide = {"version": 1, "kind": "array", "items": ["W" * 32] * 8}
    dense = dict(options, diagram_nodes=baseline_labels(too_wide))
    assert render(dense, too_wide)[0] == render(dense)[0]
    return observations


def contact_sheets(cases, out):
    _, font, _, _ = load_slide_fonts()
    for offset in range(0, len(cases), 3):
        group = cases[offset:offset + 3]
        sheet = Image.new("RGB", (2560, 750 * len(group)), (15, 23, 42))
        draw = ImageDraw.Draw(sheet)
        for row, (key, options, _) in enumerate(group):
            for col, variant in enumerate(("baseline", "prototype")):
                px, py = col * 1280, row * 750
                draw.text((px + 18, py + 4), f"{key} | {variant} | {options['title']}", font=font, fill="white")
                with Image.open(out / f"{key}_{variant}.jpg") as source:
                    sheet.paste(source, (px, py + 30))
        sheet.save(out / f"contact_sheet_{offset // 3 + 1:02}.jpg", quality=92)


def clear_caches():
    for cached in (load_slide_fonts, _fit_label, _smaller, icon_mask, icon_registry):
        cached.cache_clear()


def stats(values):
    ordered = sorted(values)
    return {"median_ms": round(statistics.median(ordered) / 1e6, 4),
            "p95_ms": round(ordered[math.ceil(len(ordered) * 0.95) - 1] / 1e6, 4),
            "n": len(ordered)}


def benchmark(cases):
    results = {}
    for mode, rounds in (("cold", 7), ("warm", 22)):
        records = []
        if mode == "warm":
            for _, options, spec in cases:
                render(options, spec)
        for repeat in range(rounds):
            for key, options, spec in cases:
                pair = {}
                for variant in (("baseline", "prototype") if repeat % 2 == 0 else ("prototype", "baseline")):
                    if mode == "cold":
                        clear_caches()
                    started = perf_counter_ns()
                    _, _, info = render(options, spec if variant == "prototype" else None)
                    pair[variant] = {"render_ns": perf_counter_ns() - started, **info}
                records.append({"fixture": key, **pair})
        by_fixture = {}
        for label, rows in [("all", records)] + [(key, [r for r in records if r["fixture"] == key]) for key, _, _ in cases]:
            b = [r["baseline"]["render_ns"] for r in rows]
            p = [r["prototype"]["render_ns"] for r in rows]
            by_fixture[label] = {"baseline": stats(b), "prototype": stats(p),
                                 "paired_delta": stats([y - x for x, y in zip(b, p)])}
        for metric in ("compose_ns", "icon_load_ns", "icon_paste_ns"):
            values = [r["prototype"][metric] for r in records if r["prototype"].get(metric)]
            by_fixture[metric] = stats(values)
        results[mode] = {"stats": by_fixture, "raw": records}
    return results


def memory(cases, variant):
    tracemalloc.start()
    for _ in range(4):
        for _, opts, spec in cases:
            render(opts, spec if variant == "prototype" else None)
    _, peak = tracemalloc.get_traced_memory()
    return {"python_peak_bytes": peak, "working_set_peak_bytes": peak_working_set()}


def peak_working_set():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ("peak_ws", "ws", "peak_paged", "paged",
                                                   "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
            ]

        ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        pid_handle = ctypes.windll.kernel32.GetCurrentProcess()
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_memory.restype = wintypes.BOOL
        if not get_memory(pid_handle, ctypes.byref(counters), counters.cb):
            raise OSError("Could not read process memory counters")
        return counters.peak_ws
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "temp" / "phase7_2")
    parser.add_argument("--memory", choices=["baseline", "prototype"])
    args = parser.parse_args()
    cases = fixtures()
    if args.memory:
        print(json.dumps(memory(cases, args.memory)))
    else:
        out = args.out
        out.mkdir(parents=True, exist_ok=True)
        observations = validate_and_save(cases, out)
        contact_sheets(cases, out)
        assets = ROOT / "backend" / "assets" / "semantic_icons"
        manifest = json.loads((assets / "sources.json").read_text(encoding="utf-8"))
        metrics = {
            "host": platform.platform(), "python": platform.python_version(), "pillow": pillow_version,
            "observations": observations,
            "role_counts": dict(Counter(icon["role"] for o in observations.values() for icon in o["icons"])),
            "assets_bytes": sum(p.stat().st_size for p in assets.iterdir()),
            "mask_bytes": sum((assets / icon["file"]).stat().st_size for icon in manifest["icons"].values()),
            "decoded_mask_bytes": 28 * 28 * len(manifest["icons"]),
            "benchmarks": benchmark(cases),
        }
        result_path = out / "results.json"
        result_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
        metrics["memory"] = {variant: json.loads(subprocess.check_output(
            [sys.executable, __file__, "--memory", variant], text=True, timeout=150,
        )) for variant in ("baseline", "prototype")}
        result_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
        print(f"{len(cases)} frame pairs, contact sheets, checks and benchmark in {out}")
