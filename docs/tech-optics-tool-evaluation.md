# Lighting: verify acquisition before fitting

**Recommendation:** on a matched native lighting task, check acquisition first, then solve. A cheap NumPy witness check caught the same deliberately shifted plate as OpenCV in both subjects. Keep OpenCV optional if already available; this narrow test found no quality or speed advantage for it.

## Controlled findings

Same-agent engineering comparison, not an independent model contest or the separate three-way scene test. Unified baseline 5b498f35a1f2d6c708053e81fcbcfc40c7c7f65e. Subjects: native-authored bronze clock on walnut and enamel kettle, each with a separate camera withheld from the fitter. Settings fixed per subject: Blender 5.2.2 LTS, Cycles CPU, 176 x 132, 128 spp, two threads, Standard display transform, -1.3 EV. The fixture knows target gains; relight.propose only reads the hero plates, never truth gains or the withheld image.

| Subject | Equal-gain native baseline held-out raw RGB MAE | Unified with wrong shifted target | Correct acquisition + same Unified fit | Protected 7x7 error, same order |
| --- | ---: | ---: | ---: | --- |
| Clock | .03259814 | .04300650 | .00018855 | .08362160 / .24082915 / .00088272 |
| Kettle | .03362898 | .04648968 | .00036310 | .09652431 / .05481841 / .00038395 |

- The same-sized target with sensor shift (.028,-.022) moved all three projected witnesses by [-5,-4] px. OpenCV 5.0.0 and NumPy 2.5.2 caught it in both scenes and agreed on [0,0] with the recapture. Unguarded Unified nevertheless returned rank 3/3 and looked worse on the independent camera. Reacquisition fixes the input, not the solver.
- Truth vs corrected gains: clock [.41,1.65,.22] vs [.41230,1.64473,.22007]; kettle [1.63,.36,.65] vs [1.63311,.35914,.63889]. Editable derivatives reopened with the intended lamp powers and original sources retained identical SHA-256. Witness geometry stayed out of the saved scene. Mean errors above are ungraded 32-bit EXR values from the same native renders as separately displayed PNGs.
- **No production promotion.** Correctly registered candidates passed the protected crop and wide image error checks but were held by the preregistered repeat noise gate. Clock minimum independent response .05158 vs .12308 threshold; kettle .04311 vs .07718. The matched boards visibly show the wrong clock dial and timber underfilled, and the kettle losing its brighter shoulder and window-centred pool. The corrected render restores those local cues at the same presentation settings. No threshold was relaxed. A higher-sample basis or lower-variance capture is the next test if certification matters. No independent art approval or model ranking is claimed.

Capture durations, summed: clock setup 32.107 s and four new candidate/fault captures 13.928 s; kettle setup 36.655 s and four capture operations 13.204 s. Process-level OpenCV calls .205-.296 s, NumPy .199-.257 s, Unified solve .011-.020 s. Includes interpreter startup/I/O for registration and shared-machine conditions. No GPU/peak RAM, token, independently measured agent effort or independent visual rating.

## Tools and when to switch

| Resource | Actual evaluation | Routing |
| --- | --- | --- |
| Blender / Cycles / bpy | Authored, rendered, reopened both editable test scenes | Use for edit, matched acquisition, rerender and readback |
| Unified relight.propose | Actual same fitter on wrong and correct inputs | Requires registered view; rank or low MAE are not pose and uniqueness certificates |
| OpenCV 5.0.0 | Actual optional normalized witness correlation in Windows Python 3.13 | Use if available; no install or speed claim |
| Pillow 12.3.0 + NumPy 2.5.2 | Actual canonical compatibility path, same decisions both scenes | Prefer for this bounded check if OpenCV absent |
| Frozen Legacy PDev Candidate 1 c13d33e41916323e941314dc0e676fde56a95bac | Read-only source scope check, no execution | Its framework lighting-engineering SKILL.md and photorealism/scripts/cycles_lab.py steer to native cycle exposure brackets. Useful diagnostically for exposure, but not an equivalent per-lamp fit with exposure locked. No quality ranking |
| Blender MCP, other MCP, atmosphere or post FX | No lane execution | No credit for these results; common MCP evaluation owned by integration |

A witness must be bound to the same camera/capture state as the render. This works on planned high-contrast patches, not arbitrary images. The guard verifies integer witness offsets, not subpixel/affine pose, exposure or scene identity. Weak, inconsistent, collinear and boundary matches are refused without silent warp or source edits.

## Reproduction

The public operator is studio3d.optics_registration.assess or its module CLI; each anchor is top-left x,y,w,h. Exit 0 registered, exit 1 misregistered/inconclusive, exit 2 invalid or runtime missing. NumPy is the default; OpenCV is optional and was tested in the already installed Python 3.13, not added to the canonical venv.

~~~powershell
py -3.13 -B -m studio3d.optics_registration WITNESS-BASE.png WITNESS-TEST.png --backend opencv --anchor 27,23,12,12 --anchor 132,30,12,12 --anchor 77,99,12,12
python -B -m unittest discover -s tests -p test_optics_registration.py
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/tool_eval_native.py -- NEW-EVIDENCE-DIR setup clock
py -3.13 -B examples/tech_optics/tool_eval_operator.py fit NEW-EVIDENCE-DIR
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/tool_eval_native.py -- NEW-EVIDENCE-DIR apply clock
py -3.13 -B examples/tech_optics/tool_eval_operator.py evaluate NEW-EVIDENCE-DIR
py -3.13 -B examples/tech_optics/tool_eval_operator.py details NEW-EVIDENCE-DIR
~~~

Repeat with kettle and a fresh directory. The full experiment intentionally executes both backends; the public operator alone needs only NumPy and Pillow. Standard venv: four tests pass, OpenCV-only test skipped; existing OpenCV interpreter: all five pass.

Evidence root: Studio3D-Benchmarks/Tool-Workflow-Evaluation/optics. PREREGISTERED.md SHA-256 82763c6904a2aadc3e82c97952b17a8bc68a6c89b0fc05b5b5cd552e97aed4cd. Each case holds matched-comparison.png, protected-held-detail-x4.png, native PNG/EXR source renders, setup/proposal/native/evaluation JSON, quality.csv, source.blend and verified-derivative.blend (registered acquisition and editability, not release approval). Logs live beside the case directories. No native binary duplicated in Git.

For Astra 6.3: consider binding provenance to camera and crop signatures automatically, decide when extra witness captures are worth their cost, and keep a separate graded beauty review. Do not generalize a bounded witness guard into silent warping of uncalibrated footage.
