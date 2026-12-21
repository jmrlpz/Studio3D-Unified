"""Capability-aware evidence from bounded local probes, never an edit authority."""

from pathlib import Path
from statistics import median
from types import SimpleNamespace

from .base import Exhausted, Missing, digest, path, read, require, root_dir, write

_VIDEO = {".mov", ".mp4"}
_STILLS = {".png", ".jpg", ".jpeg"}
_SCHEMA_VERSION = 1
_MODE = "ffmpeg_cpu_rgb_impulse_basic"
_FLOOR = 0.12
_MIN_SCALE = 0.01
_MAD_MULTIPLIER = 6
_MAX_EVENTS = 8
_PROXY_W, _PROXY_H, _GRID = 320, 192, 8


def _available(profile, key):
    value = profile.get(key) if isinstance(profile, dict) else None
    if isinstance(value, dict):
        value = value.get("status")
    return value is True or value == "available"


def _result(status, reason, **details):
    return {"schema_version": _SCHEMA_VERSION,
            "status": status, "observations": [], "artifacts": {}, "region": None,
            "reason": reason, **details}


def _region(cell):
    x, y = cell
    w, h = _PROXY_W // _GRID, _PROXY_H // _GRID
    return {
        "grid_xy": [x, y], "grid_size_xy": [_GRID, _GRID],
        "proxy_size_px": [_PROXY_W, _PROXY_H],
        "bbox_xyxy_px": [x*w, y*h, (x+1)*w, (y+1)*h],
        "bbox_xyxy_normalized": [x/_GRID, y/_GRID, (x+1)/_GRID, (y+1)/_GRID],
        "coordinates": "top-left x right y down; half-open unrotated proxy bounds, not segmentation",
    }


def _event(row, rows):
    region = _region(row["cell"])
    index = row["index"]
    return {
        "kind": "localized_temporal_impulse",
        "frame_index": index, "time_seconds": row["pts"],
        "neighbors": [{"frame_index": i, "time_seconds": rows[i]["pts"]} for i in (index-1, index+1)],
        "region": region,
        "observation": "This cell changed in the middle frame more than changes between its two neighbors support.",
        "measurement": {"normalized_rgb_impulse": row["impulse"]},
        "inference": {"label": "short transient candidate", "confidence": "limited",
                      "unknowns": ["cause", "intent", "physical location", "aesthetic effect"]},
        "correction": {
            "status": "review_only", "confidence": "limited",
            "action": "Compare the preceding and following frames at this cell. Rule out intended cuts, motion or reflections before changing any tracked source property.",
            "verification": "If an unintended source change is identified, test a separate derivative on the same timestamped views; preserve the original.",
        },
    }


def _crop_board(native_out, destination, rows, event):
    from PIL import Image, ImageDraw

    index = event["frame_index"]
    x0, y0, x1, y1 = event["region"]["bbox_xyxy_px"]
    bounds = (max(0, x0-8), max(0, y0-8), min(_PROXY_W, x1+8), min(_PROXY_H, y1+8))
    w = 3 * (bounds[2] - bounds[0])
    h = 3 * (bounds[3] - bounds[1])
    board = Image.new("RGB", (3*w, h+21), "#101c26")
    pen = ImageDraw.Draw(board)
    for j, i in enumerate((index-1, index, index+1)):
        with Image.open(native_out / f"sample-{i:03d}.png") as im:
            board.paste(im.crop(bounds).resize((w, h), Image.Resampling.NEAREST), (j*w, 0))
        pen.text((j*w+5, h+4), f"#{i}  {rows[i]['pts']:.4f}s", fill="white")
        pen.rectangle((j*w+(x0-bounds[0])*3, (y0-bounds[1])*3,
                       j*w+(x1-bounds[0])*3-1, (y1-bounds[1])*3-1),
                      outline="#f3ae32", width=1)
    board.save(destination)


def _observe_still(media, profile, out):
    """Use established display-space metrics when direct still reading is absent."""
    try:
        if not 0 < media.stat().st_size <= 32 * 1024**2:
            return _result("unsupported", "Use a nonempty PNG or JPEG of at most 32 MiB.")
    except OSError:
        return _result("unavailable", "The original still input could not be opened.")
    if _available(profile, "image"):
        return _result("direct",
                       "Caller declares still-image capability. Hand off the original without claiming a visual review.",
                       presentation="original_input", inspected=False)
    try:
        from PIL import Image
        from .imaging import critique
    except (ImportError, Missing, OSError) as exc:
        return _result("unavailable", f"Image analysis dependency unavailable: {exc}")

    try:
        source_hash = digest(media)
        expected = "PNG" if media.suffix.lower() == ".png" else "JPEG"
        with Image.open(media, formats=[expected]) as header:
            w, h = header.size
            if getattr(header, "is_animated", False):
                return _result("unsupported", "Animated image inputs need a timestamped video path.")
        report = critique(media)
        if report["source"] != source_hash:
            return _result("unavailable", "Image source changed during inspection.")
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        return _result("unsupported", f"Could not analyze a bounded still image: {exc}")
    measurement = {
        "luma_quantiles_02_50_98": report["features"]["luma"],
        "fraction_with_channel_at_or_above_254": report["features"]["clipped_channel"],
        "fraction_with_channel_at_or_below_1": report["features"]["zero_channel"],
        "raster_size_px": [w, h],
    }
    write(out / "still-critique.json", {"source_sha256": source_hash, "image_size_px": [w, h],
                                       "basis": "unregistered display-encoded RGB8", **report})
    return _result(
        "observed", "Measured display-space code values; visual judgment and physical cause are unknown.",
        observations=[{
            "kind": "still_display_statistics", "frame_index": None, "time_seconds": None,
            "region": None, "measurement": measurement,
            "observation": "RGB8 measurements over the full unregistered raster.",
            "inference": {"label": "none", "confidence": "not_assessed",
                          "unknowns": ["exposure", "semantic region", "materials", "aesthetic effect"]},
            "correction": {"status": "review_only", "confidence": "limited",
                           "checks": report["hypotheses"]},
        }],
        artifacts={"still_critique": "still-critique.json"}, inspected=True,
        presentation="still_measurements", backend="pillow_numpy_display_rgb8",
        source_sha256=source_hash,
        scope="No registration, scene or protected-material verification. Encoded extrema are not exposure proof.",
    )


def observe(media: Path, profile: dict | None, out: Path) -> dict:
    """Observe local media; a declaration may request direct audit, not prove one.

    A caller can opt in to original-video handoff with `prefer_direct_video` and
    an available `video` declaration. Otherwise use deterministic local probes.
    `image` availability enables an additional marked neighbor crop.
    """
    out = root_dir(out)
    if not out.is_dir() or any(out.iterdir()):
        raise ValueError("Evidence output must be an existing empty directory")
    media = Path(media)
    if not media.is_absolute():
        return _result("unsupported", "Supply an absolute local media path.")
    try:
        media = root_dir(media)
        if not media.is_file():
            return _result("unavailable", "Local media file is unavailable.")
    except (OSError, ValueError) as exc:
        return _result("unsupported", str(exc))

    if media.suffix.lower() in _STILLS:
        return _observe_still(media, profile, out)
    if media.suffix.lower() not in _VIDEO:
        return _result("unsupported", "Use local PNG/JPEG stills or timestamped short MP4/MOV clips.")

    if (isinstance(profile, dict) and profile.get("prefer_direct_video") is True
            and _available(profile, "video")):
        return _result("direct",
                       "Caller requested a direct audit of the original video; declared capability is unverified and no frames or visual content were inspected.",
                       presentation="original_input", inspected=False)

    native_out = out / "continuity"
    try:
        from .continuity import run

        report = run(SimpleNamespace(clip=media, out=native_out, basic=True, dry_run=False))
        rows = read(native_out / "timeline.json")
    except ValueError as exc:
        return _result("unsupported", str(exc))
    except (ImportError, Missing, Exhausted, RuntimeError, OSError) as exc:
        return _result("unavailable", str(exc))

    interior = rows[1:-1]
    scores = [r["impulse"] for r in interior]
    centre = median(scores)
    mad = median(abs(s-centre) for s in scores)
    threshold = max(_FLOOR, centre + _MAD_MULTIPLIER * max(_MIN_SCALE, mad))
    qualified = [r for r in interior if r["impulse"] >= threshold]
    best = sorted(qualified, key=lambda r: (-r["impulse"], r["index"]))[:_MAX_EVENTS]
    events = [_event(r, rows) for r in sorted(best, key=lambda r: r["index"])]
    artifacts = {"timeline": "continuity/timeline.json", "decoder_report": "continuity/report.json",
                 "contact_sheet": "continuity/events.png"}
    images = _available(profile, "image")
    if images and best:
        strongest = next(e for e in events if e["frame_index"] == best[0]["index"])
        _crop_board(native_out, out / "peak-neighbors.png", rows, strongest)
        artifacts["peak_neighbors"] = "peak-neighbors.png"
        strongest["review_artifact"] = artifacts["peak_neighbors"]
    return _result(
        "observed",
        ("Flagged a localized short transient for review." if events
         else "No three-frame impulse met the fixed significance rule; this is not proof the clip is clean."),
        observations=events, artifacts=artifacts, inspected=True,
        presentation="timestamped_images" if images else "timestamped_measurements",
        backend=_MODE,
        sample_count=report["frames"],
        source_sha256=report["source"],
        time_basis="zero-based decoded presentation order; stream best-effort PTS, seconds",
        scope="Single-frame display RGB impulse; no automatic alteration or aesthetic judgment. Endpoints, cuts, occlusion, low-amplitude effects and prolonged changes are not resolved.",
        summary={"scored_interior_frames": len(interior), "qualified_count": len(qualified),
                 "reported_count": len(events), "max_impulse": max(scores),
                 "median_impulse": centre, "mad_impulse": mad, "threshold": threshold},
    )


# Frozen from the already-corrected public R3 positive bench fixture, before
# inspecting candidate R4 effects. Upright crops avoid edges and the joint;
# protected crops sample a patch of the timber to the left of the joint. These
# are documented pixel regions, not object-ID masks. Never use them at another
# pose, projection or size. Projected bounds independently guard that scope.
_FINISH_SIZE = (256, 192)
_FINISH_ROIS = {
    "hero": {"upright": (121, 49, 129, 83), "protected_base": (92, 107, 110, 116)},
    "alternate": {"upright": (127, 46, 135, 83), "protected_base": (91, 112, 109, 121)},
}
_FINISH_ANCHORS = {
    "hero": {"upright": (118.52, 40.34, 137.44, 114.56),
             "base": (74.76, 94.96, 182.14, 145.32)},
    "alternate": {"upright": (117.55, 34.20, 138.43, 116.53),
                  "base": (67.48, 97.63, 185.30, 149.90)},
}
_RECEIPT_FILES = ("scene.json", "workshop.blend", "readback.json", "captures.json",
                  "bounds.json", "hero.png", "alternate.png")
_CAPTURE_FIELDS = {
    "camera_world_matrix", "lens_mm", "camera_clip_m", "frame", "key", "sky",
    "projection", "sensor_mm", "sensor_fit", "sensor_shift",
    "width", "height", "pixel_aspect", "device", "engine", "samples", "seed", "denoising",
    "adaptive_sampling", "exposure", "color_transform", "look", "gamma",
}


def _finish_receipt(root: Path):
    receipt_path = path(root, "receipt.json")
    receipt = read(receipt_path)
    require(receipt["schema_version"] == 1 and receipt["observed_backend"] == "blender-cycles-cpu"
            and receipt["comparison"] is True, "Expected a native CPU matched-comparison receipt.")
    files = {name: path(root, name) for name in _RECEIPT_FILES}
    actual = {}
    for name, p in files.items():
        require(p.is_file() and 0 < p.stat().st_size <= 32*1024**2, f"Missing or oversized derivative: {name}")
        actual[name] = digest(p)
        require(actual[name] == receipt["hashes"][name], f"Derivative hash mismatch: {name}")
    require(actual["scene.json"] == receipt["scene_sha256"], "Scene source digest differs from receipt.")
    captures = read(files["captures.json"])
    reopened = read(files["readback.json"])
    require(captures == receipt["captures"] and reopened == receipt["native"]
            and reopened["setup"] == "fresh-process, autoexec disabled",
            "Native captures or fresh-process readback differ from receipt.")
    require(set(captures) == set(_FINISH_ROIS)
            and captures["hero"]["camera_world_matrix"] != captures["alternate"]["camera_world_matrix"],
            "Both distinct native capture views are required.")
    require(actual["hero.png"] != actual["alternate.png"], "Identical hero and alternate bytes are ineligible.")
    return {"receipt": receipt, "receipt_sha256": digest(receipt_path),
            "captures": captures, "bounds": read(files["bounds.json"]),
            "files": files, "hashes": actual}


def _finish_anchor(bounds, view):
    w, h = _FINISH_SIZE
    for label, wanted in _FINISH_ANCHORS[view].items():
        (x0, y0, _z0), (x1, y1, _z1) = bounds[label][view]
        actual = w*x0, h*(1-y1), w*x1, h*(1-y0)
        require(all(abs(x-y) <= 1 for x, y in zip(actual, wanted, strict=True)),
                "Frozen upright/base crops do not apply to this projected view.")


def _finish_pixels(filename, rois):
    import numpy as np
    from PIL import Image

    with Image.open(filename, formats=["PNG"]) as im:
        require(im.size == _FINISH_SIZE and not getattr(im, "is_animated", False),
                "Expected a single 256x192 PNG for the registered finish crops.")
        rgb = im.convert("RGB")
        return {target: np.asarray(rgb.crop(rect), dtype=np.uint8) for target, rect in rois.items()}


def _finish_stats(array):
    import numpy as np

    luma = array @ np.array([.2126, .7152, .0722])
    return {
        "luma_code_05_50_95": [round(float(x), 4) for x in np.quantile(luma, [.05, .5, .95])],
        "fraction_any_channel_ge_254": round(float((array >= 254).any(axis=-1).mean()), 6),
        "fraction_any_channel_le_1": round(float((array <= 1).any(axis=-1).mean()), 6),
        "adjacent_luma_abs_x": round(float(np.abs(np.diff(luma, axis=1)).mean()), 4),
        "adjacent_luma_abs_y": round(float(np.abs(np.diff(luma, axis=0)).mean()), 4),
    }


def _finish_delta(before, after, rect):
    import numpy as np

    delta = after.astype(np.float32) - before
    return {
        "bbox_xyxy_px": list(rect), "px": int(before.shape[0]*before.shape[1]),
        "control": _finish_stats(before), "candidate": _finish_stats(after),
        "mean_abs_rgb8_code_delta": round(float(np.abs(delta).mean()), 4),
        "fraction_any_delta_gt_2": round(float((np.abs(delta) > 2).any(axis=-1).mean()), 6),
    }


def _finish_board(out, arrays):
    from PIL import Image, ImageDraw

    factor = 4
    board = Image.new("RGB", (376, 436), "#19242c")
    pen = ImageDraw.Draw(board)
    pen.text((132, 8), "Control", fill="white")
    pen.text((253, 8), "Candidate", fill="white")
    for j, view in enumerate(_FINISH_ROIS):
        for k, target in enumerate(("upright", "protected_base")):
            y = 27+j*205+k*155
            pen.text((5, y+10), f"{view} {target}", fill="white")
            for i, matched in enumerate(arrays[view]):
                im = Image.fromarray(matched[target])
                board.paste(im.resize((im.width*factor, im.height*factor), Image.Resampling.NEAREST),
                            (132+i*121, y))
    board.save(out / "paired-crops.png")


def inspect_finish_pair(control_dir: Path, candidate_dir: Path, out: Path) -> dict:
    """Check an archived, locked two-view native pair; report measured deltas only."""
    import time

    start = time.perf_counter()
    out = root_dir(out)
    require(out.is_dir() and not any(out.iterdir()), "Finish evidence out must already be empty.")
    failure = {"schema_version": _SCHEMA_VERSION, "views": {}, "artifacts": {}, "visual_verdict": "unjudged"}
    try:
        control_dir, candidate_dir = root_dir(control_dir), root_dir(candidate_dir)
        require(control_dir != candidate_dir, "Use two distinct derivative stages.")
        a, b = _finish_receipt(control_dir), _finish_receipt(candidate_dir)
        ga, gb = a["receipt"], b["receipt"]
        require(ga["scene_sha256"] == gb["scene_sha256"], "Finish changed the protected Scene.v1 input.")
        require(ga["finish"] is None and gb["finish"]["kind"] == "brushed_metal"
                and gb["finish"]["asset_id"] == "upright",
                "Expected a control without finish and an upright-only brushed candidate.")
        require(a["bounds"] == b["bounds"], "Projected geometry changed between crops.")
        require(ga["native"]["blender_version"] == gb["native"]["blender_version"],
                "Blender versions differ between crops.")
        # Validate the complete capture set before reading either image.
        for view in _FINISH_ROIS:
            c = a["captures"][view]
            require(_CAPTURE_FIELDS <= c.keys() and _CAPTURE_FIELDS <= b["captures"][view].keys(),
                    f"{view} is missing locked capture controls.")
            require(c == b["captures"][view], f"{view} camera/time/render controls changed.")
            denoise, samples = c["denoising"], c["samples"]
            require((c["width"], c["height"]) == _FINISH_SIZE and c["engine"] == "CYCLES"
                    and c["device"] == "CPU" and c["color_transform"] == "AgX"
                    and c["pixel_aspect"] == [1, 1] and c["projection"] == "PERSP"
                    and type(denoise) is bool and type(samples) is int
                    and samples >= (8 if denoise else 64),
                    f"{view} does not meet the paired CPU render policy.")
            _finish_anchor(a["bounds"], view)
        bindings = {"scene_sha256": ga["scene_sha256"], "control_receipt_sha256": a["receipt_sha256"],
                    "candidate_receipt_sha256": b["receipt_sha256"], "views": {}}
        views, arrays = {}, {}
        for view, rois in _FINISH_ROIS.items():
            f = f"{view}.png"
            arrays[view] = _finish_pixels(a["files"][f], rois), _finish_pixels(b["files"][f], rois)
            bindings["views"][view] = dict(control_png_sha256=a["hashes"][f], candidate_png_sha256=b["hashes"][f])
            for sample, filename in ((a, a["files"][f]), (b, b["files"][f])):
                require(digest(filename) == sample["hashes"][f], "Capture bytes changed during measurement.")
            views[view] = {target: _finish_delta(arrays[view][0][target], arrays[view][1][target], rect)
                           for target, rect in rois.items()}
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        return {"status": "rejected", "reason": str(exc), **failure}
    except (OSError, ImportError) as exc:
        return {"status": "inconclusive", "reason": str(exc), **failure}
    result = {
        "schema_version": _SCHEMA_VERSION,
        "status": "measured", "reason": "Matching native controls and frozen target crops; display metrics are advisory only.",
        "views": views, "bindings": bindings, "visual_verdict": "unjudged",
        "basis": "RGB8 code values; weighted display luma, not linear radiance. Frame crops are documented native 256x192 pixel coordinates, top-left origin and half-open.",
        "scope": "No brush direction, causal material or artistic improvement proof. The protected crop can change via indirect lighting even with unchanged protected source properties.",
        "artifacts": {"crop_board": "paired-crops.png", "report": "paired-crops.json"},
        "seconds": time.perf_counter()-start,
    }
    _finish_board(out, arrays)
    write(out / result["artifacts"]["report"], result)
    return result
