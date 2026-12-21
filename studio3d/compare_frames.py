# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare two already matched PNG renders without resampling or registration."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import warnings

import numpy as np
from PIL import Image


MAX_PIXELS = 16_000_000
MAX_PNG_BYTES = 128 * 1024 * 1024
MAX_RECORD_BYTES = 64 * 1024
RECORD_FIELDS = {
    "scene_id", "camera_to_world", "horizontal_fov_deg", "lens_mm",
    "exposure_ev", "time_seconds", "seed", "samples", "renderer_id", "lighting_id",
}
IDENTIFIERS = {"scene_id", "renderer_id", "lighting_id"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_bounded(path, limit):
    with path.open("rb") as source:
        data = source.read(limit + 1)
    require(len(data) <= limit, f"{path}: file exceeds {limit} bytes")
    return data


def read_png(path):
    data = read_bounded(path, MAX_PNG_BYTES)
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data), formats=["PNG"]) as source:
            require(source.width * source.height <= MAX_PIXELS,
                    f"{path}: exceeds {MAX_PIXELS} pixels")
            require(getattr(source, "n_frames", 1) == 1, f"{path}: animated PNG")
            source.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as source:
            return source.convert("RGB"), hashlib.sha256(data).hexdigest()


def json_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate capture field: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"nonfinite JSON constant: {value}")


def finite(value):
    if type(value) not in (float, int):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def read_capture(path, digest, dimensions):
    record = json.loads(read_bounded(path, MAX_RECORD_BYTES),
                        object_pairs_hook=json_object, parse_constant=reject_constant)
    require(isinstance(record, dict), f"{path}: expected a capture object")
    for key in RECORD_FIELDS - {"lens_mm"}:
        require(key in record, f"{path}: missing {key}")

    hash_fields = [key for key in ("sha256", "png_sha256") if key in record]
    require(hash_fields, f"{path}: missing sha256 or png_sha256")
    normalized_hashes = []
    for key in hash_fields:
        value = record[key]
        require(isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value),
                f"{path}: invalid {key}")
        normalized_hashes.append(value.lower())
    require(len(set(normalized_hashes)) == 1, f"{path}: conflicting SHA-256 aliases")
    require(normalized_hashes[0] == digest, f"{path}: PNG SHA-256 mismatch")

    legacy_size = "width" in record or "height" in record
    alias_size = "size_px" in record
    require(legacy_size or alias_size, f"{path}: missing width/height or size_px")
    if legacy_size:
        require(all(type(record.get(axis)) is int for axis in ("width", "height")),
                f"{path}: width and height must both be integers")
        width, height = record["width"], record["height"]
    if alias_size:
        size = record["size_px"]
        require(isinstance(size, list) and len(size) == 2 and all(type(n) is int for n in size),
                f"{path}: size_px must be a two-integer list")
        if legacy_size:
            require((width, height) == tuple(size), f"{path}: conflicting dimension aliases")
        width, height = size
    for axis, actual, expected in zip(("width", "height"), (width, height), dimensions):
        require(actual == expected, f"{path}: PNG {axis} mismatch")
    camera = record["camera_to_world"]
    require(isinstance(camera, list) and len(camera) == 16 and all(map(finite, camera)),
            f"{path}: camera_to_world must contain 16 finite row-major numbers")
    for key in IDENTIFIERS:
        require(isinstance(record[key], str) and bool(record[key].strip()),
                f"{path}: {key} must be a nonempty string")
    for key in {"horizontal_fov_deg", "exposure_ev", "time_seconds", "lens_mm"} & record.keys():
        require(finite(record[key]), f"{path}: {key} must be finite")
    require(0 < record["horizontal_fov_deg"] < 180, f"{path}: FOV must be between 0 and 180")
    if "lens_mm" in record:
        require(record["lens_mm"] > 0, f"{path}: lens_mm must be positive")
    for key in ("seed", "samples"):
        require(type(record[key]) is int, f"{path}: {key} must be an integer")
    require(record["samples"] > 0, f"{path}: samples must be positive")
    return record


def read_regions(raw_regions, dimensions):
    regions = {}
    width, height = dimensions
    for name, *coordinates in raw_regions:
        require(bool(name.strip()) and name not in regions, f"invalid or duplicate region: {name!r}")
        x0, y0, x1, y1 = map(int, coordinates)
        require(0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height,
                f"region {name!r}: expected nonempty half-open bounds inside {width}x{height}")
        regions[name] = [x0, y0, x1, y1]
    return regions


def stats(before, after, bounds):
    x0, y0, x1, y1 = bounds
    total_difference = 0
    channel_sums = np.zeros((2, 3), dtype=np.uint64)
    for y in range(y0, y1, 64):
        chunk = (slice(y, min(y + 64, y1)), slice(x0, x1))
        left = before[chunk]
        right = after[chunk]
        total_difference += int(np.abs(np.subtract(left, right, dtype=np.int16)).sum())
        channel_sums[0] += left.sum(axis=(0, 1), dtype=np.uint64)
        channel_sums[1] += right.sum(axis=(0, 1), dtype=np.uint64)
    area = (x1 - x0) * (y1 - y0)
    luma = (channel_sums @ np.array([0.2126, 0.7152, 0.0722])) / area
    return {
        "bounds_xyxy": bounds,
        "mae_rgb_0_255": total_difference / (3 * area),
        "mean_luma_baseline_0_255": float(luma[0]),
        "mean_luma_revised_0_255": float(luma[1]),
    }


def write_fresh(out, board, report):
    # mkdir is the exclusive reservation. Existing paths are never removed.
    out.mkdir(exist_ok=False)
    created = []
    try:
        board_path = out / "board.png"
        with board_path.open("xb") as stream:
            created.append(board_path)
            board.save(stream, format="PNG")
        report_path = out / "comparison.json"
        with report_path.open("x", encoding="utf-8", newline="\n") as stream:
            created.append(report_path)
            stream.write(report)
    except BaseException:
        for path in reversed(created):
            path.unlink()
        out.rmdir()
        raise


def compare(args):
    require(not args.change or args.captures, "--change requires --captures")
    require(not args.out.exists() and not args.out.is_symlink(),
            f"{args.out}: output path already exists")
    baseline, baseline_hash = read_png(args.baseline)
    revised, revised_hash = read_png(args.revised)
    require(baseline.size == revised.size, "PNG dimensions do not match")
    width, height = baseline.size
    regions = read_regions(args.region, baseline.size)
    changed = []
    if args.captures:
        first = read_capture(args.captures[0], baseline_hash, baseline.size)
        second = read_capture(args.captures[1], revised_hash, revised.size)
        require(("lens_mm" in first) == ("lens_mm" in second), "lens_mm presence differs")
        changed = sorted(key for key in RECORD_FIELDS if first.get(key) != second.get(key))
        unexpected = [key for key in changed if key != args.change]
        require(not unexpected, f"capture fields differ: {', '.join(unexpected)}")

    before, after = np.asarray(baseline), np.asarray(revised)
    result = {
        "width": width,
        "height": height,
        "baseline_sha256": baseline_hash,
        "revised_sha256": revised_hash,
        "capture_metadata_checked": bool(args.captures),
        "allowed_capture_change": args.change,
        "changed_capture_fields": changed if args.captures else None,
        "whole_image": stats(before, after, [0, 0, width, height]),
        "regions": {name: stats(before, after, bounds) for name, bounds in regions.items()},
        "board": "board.png",
        "board_order": ["baseline", "revised"],
        "method": "Stored RGB8 samples, alpha ignored; encoded-domain luma; no registration or art-quality assessment.",
    }
    report = json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False) + "\n"
    board = Image.new("RGB", (2 * width, height))
    board.paste(baseline, (0, 0))
    board.paste(revised, (width, 0))
    write_fresh(args.out, board, report)
    print(report, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--revised", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path,
                        help="new output directory; parent must already exist")
    parser.add_argument("--captures", nargs=2, type=Path, metavar=("BEFORE_JSON", "AFTER_JSON"),
                        help="capture settings plus sha256 (or png_sha256) and width/height (or size_px)")
    parser.add_argument("--change", choices=["lighting_id", "exposure_ev"])
    parser.add_argument("--region", nargs=5, action="append", default=[],
                        metavar=("NAME", "X0", "Y0", "X1", "Y1"))
    args = parser.parse_args()
    try:
        compare(args)
    except (ValueError, OSError, SyntaxError, UnicodeError, RecursionError,
            MemoryError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        print(f"compare_frames: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
