"""Offline adaptive routing. A plan is not an execution or a capability probe."""
from copy import deepcopy
import math
import re
import unicodedata

_CAPABILITIES = ("video", "image", "coding", "spatial", "context")
_STATUSES = ("available", "limited", "unavailable", "unknown")
_ENGINES = ("auto", "three", "blender")
_RENDERED_BACKENDS = {"three": "three-webgl2", "blender": "blender-cycles-cpu"}
_SCENE = "schemas/Scene.v1.json"

# Deliberately bounded: the builder makes one fixture, not an arbitrary
# assembly. Recognize whole clauses, not incidental keyword co-occurrence.
_STAND = re.compile(
    r"(?:please |could you )?(?:make|build|create|model|design) "
    r"(?:(?:me )?(?:a|an|the) )?(?:(?:small|compact|simple) )?"
    r"(?:(?:bench|benchtop|workbench|tabletop) (?:inspection )?stand|inspection stand)"
    r"(?: for (?:a |the )?(?:small )?clockmaker(?:'s)?(?: workshop| bench| workbench)?)?"
)
_ATTACHMENT = re.compile(
    r"(?:(?:keep|leave) |(?:seat|mount|fix|attach) )(?:its |the |a )?"
    r"brushed brass upright (?:fixed to|attached to|flush on|on|to) "
    r"(?:a |the |its )?dark (?:timber|wood) base"
)
_REVIEW = re.compile(
    r"(?:clearly )?(?:show|display|reveal|highlight) (?:the |its )?joint(?: clearly)? "
    r"(?:in|with) (?:an |the )?interactive (?:(?:tabletop|bench) )?(?:review|preview|view)"
)


def _fixture(brief):
    normalized = unicodedata.normalize("NFKC", brief).casefold().replace("’", "'")
    clauses = [" ".join(line.split()) for line in re.split(r"[.;!\n]+", normalized) if line.strip()]
    return len(clauses) == 3 and all(
        pattern.fullmatch(clause) is not None
        for pattern, clause in zip((_STAND, _ATTACHMENT, _REVIEW), clauses, strict=True)
    )


def _capability(profile, name):
    given = profile.get(name)
    evidence = None
    if isinstance(given, dict):
        evidence = given.get("evidence")
        given = given.get("status")
    if type(given) is bool:
        given = "available" if given else "unavailable"
    status = given if isinstance(given, str) and given in _STATUSES else "unknown"
    supplied = isinstance(given, str) and given in _STATUSES
    reason = (
        "Caller declaration only; not verified."
        if supplied else "No usable capability declaration; no probe performed."
    )
    return {
        "status": status,
        "reason": reason,
        "evidence": (
            {"source": "caller_declaration", "detail": evidence.strip()[:240] or None}
            if supplied and isinstance(evidence, str)
            else {"source": "caller_declaration", "detail": None} if supplied else None
        ),
        "confidence": "low" if status != "unknown" else "unknown",
        "override": None,
    }


def _step(step, route, reason, fallback):
    return {"id": step, "route": route, "reason": reason, "fallback": fallback}


def _steps(bench, profile, capabilities):
    has = lambda key: capabilities[key]["status"] == "available"
    coding = has("coding") and has("spatial")
    if bench:
        author = _step(
            "author", "structured",
            "The bounded assembly brief maps to an editable metric blockout, not a finished asset.",
            "Keep the brief and author natively if the fixed fixture cannot honor it.",
        )
    elif coding:
        author = _step(
            "author", "direct", "The caller declares coding and spatial ability; no fixture is suitable.",
            "Use a scoped native brief, then audit dimensions and contact.",
        )
    else:
        author = _step(
            "author", "structured", "No fixture is suitable and coding or spatial capability is not declared available.",
            "Use the native handoff; define real dimensions and protected elements before authoring.",
        )

    still = (
        _step("inspect_still", "direct", "Image inspection is caller-declared.",
              "Use numeric measurements and state which artistic decisions remain unverified.")
        if has("image") else
        _step("inspect_still", "compensated", "Image inspection is not declared available.",
              "Prefer measured contact, framing and known region coordinates over a visual verdict.")
    )
    if profile.get("prefer_direct_video") is True and has("video"):
        motion = _step("inspect_motion", "direct",
                       "Direct video is explicitly preferred and video capability is declared, not verified.",
                       "On read failure, decode timestamps and frames; report text observations if images are unavailable.")
    elif has("image"):
        motion = _step("inspect_motion", "compensated",
                       "Use ordered timestamps, frames and crops when direct video is not requested or supported.",
                       "Report frame indices and neutral measurements if image viewing fails.")
    else:
        motion = _step("inspect_motion", "structured",
                       "Direct video is not selected and image capability is not declared available.",
                       "Prefer text with decoded frame/time and measured regions; hold uncertain claims.")

    context = (
        _step("record", "assisted", "Context ability is caller-declared; keep review selective.",
              "Keep artifact links and evidence rather than duplicating large outputs.")
        if has("context") else
        _step("record", "structured", "Context capacity is unknown or limited.",
              "Use a concise handoff with the locked brief, measured checks and accepted state.")
    )
    return [
        author,
        _step("preview", "assisted", "An engine preference does not prove a usable renderer.",
              "Check the actual backend and label any schematic or unavailable result."),
        still, motion,
        _step("verify", "structured", "Technical evidence and human quality approval are independent.",
              "Retain the accepted source when comparison, protection, or visual evidence is missing."),
        context,
    ]


def _brief_parts(brief, bench, engine):
    intent = {"request": brief}
    physical = {"units": "m", "basis": "right-handed Z-up"}
    constraints = {"requested_engine": engine, "source_contract": _SCENE if bench else None}
    verification = {
        "acceptance": "Pending evidence; a plan alone does not verify delivery.",
        "technical_and_artistic_separate": True,
    }
    unknowns = ["Actual renderer and device.", "Artistic quality and user acceptance."]
    if bench:
        intent.update(subject="bench inspection stand", focus="upright-to-base joint",
                      surface_intent={"upright": "brushed brass", "base": "dark timber"})
        physical.update(
            relationship="Upright foot sits flush on the base with support over the entire footprint.",
            base_size_m=[0.120, 0.070, 0.016],
            assumptions=[
                "Base dimensions are fixed by the bench preset, not inferred from the wording.",
                "Prototype geometry and surface colors are provisional; brushed grain and timber finish are unverified.",
            ],
        )
        constraints.update(
            delivery="Interactive tabletop review requested; an offline diagnostic is not that delivery.",
            interchange_basis="glTF Y-up",
            protected=["base", "stage", "camera", "lights"],
            edit_scope=["upright"],
        )
        verification.update(
            target="upright-to-base joint", contact_tolerance_m=0.0002,
            support="Check the full footprint, not only the origin.",
            views=["hero", "public_alternate", "separate_withheld"],
            quick_preview_px=[256, 192],
            controls=["camera", "lights", "seed"],
            acceptance="Hold for unaffected protected properties, source reopen and local replacement matching fresh load.",
        )
        unknowns.extend(["Reference, observer and finish beyond the preset blockout.", "Actual preview and interaction availability."])
    else:
        intent["scope"] = "The caller's text remains authoritative; no object was inferred."
        physical["assumptions"] = ["No dimensions, support geometry or materials were inferred."]
        constraints["delivery"] = "Preserve the stated deliverable and constraints in a native handoff."
        verification["next"] = "Extract authoritative dimensions and protected features, then capture the smallest matched evidence."
        unknowns.append("Native authoring details not established by this plan.")
    return {"intent": intent, "physical_world": physical, "constraints": constraints,
            "verification": verification}, unknowns


def _preview_intent(bench, engine):
    if not bench:
        return {"primary": None, "fallback": None, "fallback_on": [],
                "reason": "A native handoff does not create a previewable fixture."}
    if engine == "auto":
        return {"primary": "three", "fallback": "blender",
                "fallback_on": ["diagnostic", "unavailable"],
                "reason": "Try Three.js for interactive review; only consider a bounded Blender CPU proof if no render is available."}
    return {"primary": engine, "fallback": None, "fallback_on": [],
            "reason": "Explicit renderer choice; no silent engine substitution."}


def plan(brief: str, profile: dict | None = None, engine: str = "auto") -> dict:
    """Return a JSON-compatible four-part brief and per-step execution hints."""
    if not isinstance(brief, str) or not brief.strip() or len(brief.encode("utf8")) > 16384:
        raise ValueError("Use a nonempty UTF-8 brief of at most 16 KiB.")
    if profile is not None and not isinstance(profile, dict):
        raise ValueError("Profile must be a JSON object or null.")
    if engine not in _ENGINES:
        raise ValueError("Engine must be auto, three or blender.")
    profile = profile or {}
    capabilities = {key: _capability(profile, key) for key in _CAPABILITIES}
    bench = _fixture(brief)
    four_part, unknowns = _brief_parts(brief, bench, engine)
    return {
        "schema_version": 1,
        "brief": four_part,
        "route": {
            "kind": "bench_stand" if bench else "native",
            "reason": (
                "A positive stand, brass-to-timber attachment and joint review match the bounded fixture."
                if bench else
                "An unsupported or additional requirement would be lost in the bounded bench fixture."
            ),
            "requested_engine": engine,
            "preview": _preview_intent(bench, engine),
            "steps": _steps(bench, profile, capabilities),
        },
        "capabilities": capabilities,
        "unknowns": unknowns,
        "scene_contract": _SCENE if bench else None,
    }



def after_preview(plan: dict, preview: dict) -> dict:
    """Attach one stage outcome without changing the request or running a probe.

    The integrated caller passes its trusted stage receipt. If a non-primary
    stage is in fact attempted, pass its attempted_engine explicitly (or that
    stage's explicit requested_engine). A fallback is advice, not execution:
    the caller must confirm local readiness before trying it.
    """
    result = deepcopy(plan)
    desired = result["route"]
    intended = desired.get("preview") or _preview_intent(
        desired["kind"] == "bench_stand", desired["requested_engine"]
    )
    prior = result.get("realized_preview", {})
    attempts = prior.get("attempts", [])
    if "realized_preview" not in result:
        expected = intended["primary"]
    else:
        expected = (prior.get("fallback") or {}).get("engine")
    reported_engine = preview.get("attempted_engine", preview.get("requested_engine"))
    # 'auto' names a request, not an actual attempt; old first-stage receipts
    # use it for Three.js. Never let it silently denote a fallback attempt.
    attempted = intended["primary"] if reported_engine in (None, "auto") else reported_engine
    raw_status = preview.get("status")
    raw_reason = preview.get("reason")
    detail = raw_reason.strip()[:600] if isinstance(raw_reason, str) else ""
    backend = preview.get("observed_backend")
    status, reason, fallback, observed_backend = raw_status, detail, None, None

    if raw_status == "skipped":
        attempted = None
        reason = detail or "No preview stage was run."
    elif expected is None or attempted != expected:
        status = "rejected"
        reason = "This engine attempt does not match the requested or permitted preview route."
    elif raw_status not in ("rendered", "diagnostic", "unavailable", "failed"):
        status = "rejected"
        reason = "The stage did not report a recognized execution status."
    elif raw_status == "rendered":
        if backend != _RENDERED_BACKENDS[attempted]:
            status = "rejected"
            reason = "A rendered claim needs an observed backend consistent with the engine attempt."
        else:
            observed_backend = backend
            reason = detail or "Preview stage reported matching rendered readback."
    else:
        reason = detail or f"Preview stage status: {raw_status}."
        if not attempts and raw_status in intended["fallback_on"] and intended["fallback"]:
            fallback = {
                "engine": intended["fallback"],
                "reason": "No Three.js render was verified. Try one local Blender CPU proof only if ready.",
                "readiness": "unverified",
            }

    rec = {"route": attempted if attempted in ("three", "blender") else None,
           "status": status, "reason": reason, "observed_backend": observed_backend}
    if status not in ("skipped", "rejected"):
        attempts = [*attempts, rec.copy()]
    result["realized_preview"] = rec | {
        "attempts": attempts,
        "fallback": fallback,
        "evidence_source": "trusted preview stage receipt; no model capability probe",
    }
    return result

_FINISH_KIND = "weak_directional_finish"
_FINISH_PRESET = {"kind": "brushed_metal", "asset_id": "upright", "axis": "z", "spacing_m": 0.0002}


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _finish_witness(row):
    """Read a trusted observation envelope only; this is not file/quality validation."""
    if not isinstance(row, dict) or row.get("kind") != _FINISH_KIND or row.get("status") != "observed" or row.get("asset_id") != "upright":
        return None
    artifact, capture = row.get("artifact"), row.get("capture")
    if not isinstance(artifact, dict) or not isinstance(capture, dict):
        return None
    if (artifact.get("view") not in ("hero", "alternate")
            or artifact.get("size_px") != [256, 192]
            or not all(_hash(artifact.get(key)) for key in ("sha256", "scene_sha256", "receipt_sha256"))
            or capture.get("status") != "rendered"
            or capture.get("observed_backend") != _RENDERED_BACKENDS["blender"]
            or capture.get("contact_pass") is not True):
        return None
    region = artifact.get("bbox_xyxy_px")
    if not isinstance(region, list) or len(region) != 4 or not all(type(v) is int for v in region):
        return None
    x0, y0, x1, y1 = region
    if not (0 <= x0 < x1 <= 256 and 0 <= y0 < y1 <= 192):
        return None
    detail = row.get("observation")
    if not isinstance(detail, str) or not detail.strip() or len(detail) > 500:
        return None

    wall = capture.get("elapsed_s")
    cost = None
    if type(wall) in (int, float) and 0 < wall <= 3600 and math.isfinite(wall):
        cost = {"wall_seconds": wall, "scope": "Archived source capture stage; not the finish experiment."}
    return {
        "kind": _FINISH_KIND, "asset_id": "upright", "observation": detail.strip(),
        "view": artifact["view"], "size_px": artifact["size_px"].copy(),
        "bbox_xyxy_px": region.copy(), "coordinates": "top-left, half-open display-pixel ROI",
        "artifact_sha256": artifact["sha256"], "scene_sha256": artifact["scene_sha256"],
        "receipt_sha256": artifact["receipt_sha256"], "observed_backend": capture["observed_backend"],
        "observed_cost": cost,
    }


def choose_finish(plan: dict, observations: list[dict]) -> dict:
    """Decide one optional native test from a trusted, independently bound visual observation.

    Source capture and scene/artifact hashes are identity evidence, not a claim
    their bytes were read here. The caller verifies them and owns any experiment.
    """
    hold = {"status": "none", "preset": None, "max_attempts": 0, "accepted_state": "unchanged"}
    route = plan["route"]
    direction = plan["brief"]
    scope = direction["constraints"]
    if (route["kind"] != "bench_stand"
            or direction["intent"].get("surface_intent", {}).get("upright") != "brushed brass"
            or scope.get("edit_scope") != ["upright"]
            or "upright" in scope.get("protected", [])):
        return hold | {"reason": "Keep native handoff or existing material; no authorized brushed-brass fixture target."}
    if route["requested_engine"] not in ("auto", "blender"):
        return hold | {"reason": "This scoped comparison needs Blender; do not override the requested renderer."}

    witnesses = (_finish_witness(row) for row in observations) if isinstance(observations, list) else ()
    witness = next((row for row in witnesses if row is not None), None)
    if witness is None:
        return hold | {"reason": "No bound upright finish observation on a rendered, contact-verified native view."}
    return {
        "status": "proposed", "preset": _FINISH_PRESET.copy(), "max_attempts": 1,
        "requested_engine": route["requested_engine"], "test_engine": "blender",
        "accepted_state": "unchanged",
        "reason": "The reviewed upright has weak directional finish evidence. Test a restrained longitudinal brush without changing its geometry or the light rig.",
        "evidence": witness,
        "estimated_cost": {"wall_seconds_range": [8, 45],
                           "scope": "Two local CPU native stages at 256x192 (two views, save/reopen/GLB check); estimate only, not token or call count."},
        "comparison": {
            "comparison_mode": True,
            "views": ["hero", "alternate"],
            "controls": ["same corrected scene", "camera", "lights", "AgX", "samples", "seed", "denoise"],
            "portable_scope": "Do not assume the native directional shader transfers to GLB.",
        },
        "retain_if": "Native reopen and unchanged protected state pass; full footprint remains supported within 0.2 mm. Human matched-view review must still prefer the machining cue without coarse grooves.",
        "stop_if": "Unbound or mismatched evidence, technical regression or no clear finish improvement. Retain the prior accepted source; no automatic adoption.",
    }
