# Evaluation protocol

Run the included smoke tests against a fresh extraction and record the commit,
Python version, OS and Blender version. Use the same renderer, scene, camera
and color management for matched-image comparisons. Record mistakes and manual
intervention, not only successful outputs. Keep private inputs and their
original license terms separate from reproducible tests.

To compare native and assisted authoring, use fresh model contexts, equivalent
briefs and budgets, independently authored editable outputs and blind visual
review. Record completion, active time, rendering time and measurable quality
separately. A smoke test or a smaller pixel delta is not proof that the toolkit
makes models better. No such superiority claim is made for this preview.

Windows 11 smoke verification: the original surface JSON produced three PNG
maps, Blender 5.2.2 LTS packed them into an editable material and rendered a
small CPU Cycles frame, and the standalone inventory script reopened that file.
The default tests verify source CLI, surface outputs, exclusive writes and a
known-change matched-frame comparison. No performance advantage is claimed.
