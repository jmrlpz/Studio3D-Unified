"""Capability-aware evidence from bounded local probes, never an edit authority."""

from pathlib import Path
from statistics import median
from types import SimpleNamespace

from .base import Exhausted, Missing, read, root_dir

_VIDEO = {".mov", ".mp4"}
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
    return {"status": status, "observations": [], "artifacts": {}, "region": None,
            "reason": reason, **details}


def _region(cell):
    x, y = cell
    w, h = _PROXY_W // _GRID, _PROXY_H // _GRID
    return {
        "grid_xy": [x, y], "grid_size_xy": [_GRID, _GRID],
        "proxy_size_px": [_PROXY_W, _PROXY_H],
        "bbox_xyxy_px": [x*w, y*h, (x+1)*w, (y+1)*h],
        "coordinates": "top-left x right y down; half-open unrotated proxy bounds, not segmentation",
    }


def _event(row):
    region = _region(row["cell"])
    return {
        "kind": "localized_temporal_impulse",
        "frame_index": row["index"], "time_seconds": row["pts"],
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

    if media.suffix.lower() not in _VIDEO:
        return _result("unsupported", "This evidence adapter only localizes short MP4 or MOV clips; use the native critique path for stills.")

    if (isinstance(profile, dict) and profile.get("prefer_direct_video") is True
            and _available(profile, "video")):
        return _result("direct",
                       "Caller requested a direct audit of the original video; declared capability is unverified and no frames or visual content were inspected.",
                       presentation="original_input", inspected=False)

    from .continuity import run

    native_out = out / "continuity"
    try:
        report = run(SimpleNamespace(clip=media, out=native_out, basic=True, dry_run=False))
        rows = read(native_out / "timeline.json")
    except ValueError as exc:
        return _result("unsupported", str(exc))
    except (Missing, Exhausted, RuntimeError, OSError) as exc:
        return _result("unavailable", str(exc))

    interior = rows[1:-1]
    scores = [r["impulse"] for r in interior]
    centre = median(scores)
    mad = median(abs(s-centre) for s in scores)
    threshold = max(_FLOOR, centre + _MAD_MULTIPLIER * max(_MIN_SCALE, mad))
    qualified = [r for r in interior if r["impulse"] >= threshold]
    best = sorted(qualified, key=lambda r: (-r["impulse"], r["index"]))[:_MAX_EVENTS]
    events = [_event(r) for r in sorted(best, key=lambda r: r["index"])]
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
