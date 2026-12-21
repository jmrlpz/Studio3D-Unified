---
name: physical-simulation
description: Implement believable physics, glass fractures, impact damage, destruction, debris, constraints and persistent reversible simulation.
---

# Physical simulation and damage

For measured clearance use `pdev.py native audit` with named mesh and support. See the coordinator for paths. If unavailable, check evaluated motion in steps.

Use correct units, plausible masses, collision shapes and fixed-step simulation. Separate render meshes from collision meshes. Validate contact stability, penetration, tunneling, energy behavior and deterministic seed/state where needed. Use continuous collision detection selectively for fast or thin objects; avoid brute-force substeps without profiling.

For fracture-specific construction see [Glass](glass.md).

Trigger damage from a simulation event with stable ID, contact point/normal, severity, timestamp and seed. Use authored fracture variants or prefractured mesh with event-specific selection; allocate fragments to a bounded budget. Preserve persistent damage through playback, cutaways and replay. For rewind use explicit state snapshots plus deterministic event replay; do not assume negative integration of collisions is reversible. Validate repeated impact, different device types, low/high severity, close camera, no damage before event, and round-trip seek/rewind. Preserve collision and media synchronization contracts.
