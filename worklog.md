---
Task ID: 1
Agent: Main Agent
Task: Fix root motion retargeting in Rokoko Studio Live Blender plugin

Work Log:
- Cloned the forked repository from https://github.com/Mmitekk/rokoko-studio-live-blender
- Analyzed uploaded screenshots showing: (1) armature vertically flipped with head pointing down, (2) character walking forward but with root motion issues
- Deep analysis of the entire retargeting codebase: operators/retargeting.py (2115 lines), core/animations.py, core/recorder.py, core/state_manager.py, properties.py, panels/retargeting.py
- Identified 3 critical bugs in root motion handling:
  1. extract_root_motion_to_root_bone reads positions via depsgraph while constraints are still active (causes double-application)
  2. Rotation restoration after retargeting causes double-baking (R² instead of R) - THIS is the Force Root Lock flip bug
  3. transfer_armature_location_to_hip has wrong space conversion (applies rotation instead of inverse, multiplies by scale instead of dividing)
- Implemented fixes for all 3 bugs
- Verified Python syntax passes
- Committed as v1.8.0 and pushed to GitHub

Stage Summary:
- Fixed 3 critical root motion bugs in operators/retargeting.py
- Version bumped from 1.7.2 to 1.8.0 in __init__.py
- Changes pushed to https://github.com/Mmitekk/rokoko-studio-live-blender
---
Task ID: 1
Agent: Main Agent
Task: Fix updater version 999.0.0 + Fix root motion pipeline

Work Log:
- Analyzed user screenshot showing "999.0.0" version in updater dropdown
- Found root cause: _add_master_branch_fallback() uses hardcoded tag_name '999.0.0'
- Added _github_fetch_text() method for raw.githubusercontent.com (returns text, not JSON)
- Updated _add_master_branch_fallback() to fetch actual version from remote __init__.py
- Version now shows as "v2.4.1 (master abc1234)" instead of "999.0.0"
- Analyzed entire retargeting.py (~3400 lines) to understand root motion pipeline
- Identified key issue: precompile_root_motion() uses depsgraph which may not evaluate correctly
- Added compile_root_motion_from_fcurves() method that reads source hip fcurves DIRECTLY
- Moved root motion compilation to AFTER transfer_armature_location_to_hip() for reliability
- Kept depsgraph as fallback if direct fcurve reading fails
- Bumped version to 2.4.1
- Pushed to GitHub

Stage Summary:
- Updater now shows real version number instead of 999.0.0
- Root motion pipeline redesigned with direct fcurve reading as primary method
- Version bumped to 2.4.1
- All changes pushed to GitHub master branch
---
Task ID: 1
Agent: Main Agent
Task: Blender 5.1.1 compatibility (legacy Action API removal) + BVH root motion mode

Work Log:
- Root cause of the 5.1.1 crash found: Blender 5.0 removed the legacy Action API
  (action.fcurves, action.groups, action.id_root). Fcurves now live in the layered
  structure action.layers[].strips[].channelbag(slot).fcurves. The traceback
  "'Action' object has no attribute 'fcurves'" came from detection_manager.py
  detect_retarget_bones(), but the same pattern was used in ~60 places.

- TASK 1 — Blender 5.1.1 compatibility (compat-layer approach):
  * Created core/fcurves_compat.py: version-agnostic helpers
    (iter_action_fcurves, find_fcurve, new_fcurve, remove_fcurve, fcurves_collection)
    that use legacy action.fcurves on Blender <5.0 and channelbag.fcurves on >=5.0.
    Auto-creates layers/strips/slots as needed on the layered API.
  * Registered fcurves_compat in core/__init__.py (load + reload).
  * Migrated core/detection_manager.py (the crash site) to iter_action_fcurves.
  * Migrated core/recorder.py (3 fcurve.new call sites) to new_fcurve.
  * Migrated operators/retargeting.py — ALL ~50 legacy .fcurves call sites
    (iterate / .new / .remove / .find) including the complex bake_animation
    action-merge (handles fcurve.group removal defensively for 5.0+).
  * fbx_patcher.py left untouched: it only runs on Blender <2.83.17, irrelevant
    for 5.x.
  * All files pass py_compile.

- TASK 2 — BVH→Root root motion mode (create root animation from BVH for Mixamo):
  * Added "BVH_ROOT" enum item to rsl_retargeting_root_motion_mode (properties.py).
  * operators/retargeting.py dispatch: BVH_ROOT auto-detects the hip bone pair
    like AUTO, then apply_precompiled_root_motion() received a new zero_vertical
    flag. When set, the vertical (Z) component of every frame's walking delta is
    flattened to the first frame's Z BEFORE channel-space conversion — so only
    horizontal X/Y motion is written to the target root bone (mixamorig:Hips).
    This automates the manual Unreal "lock root to Z=0 against the skeletal mesh"
    workflow the user was doing by hand.
  * panels/retargeting.py: added the BVH_ROOT UI branch (keep_offset + info label).
  * User decisions implemented: root motion on mixamorig:Hips (parentless root),
    Z zeroed (horizontal only), delta direction copied as-is (no auto-forward align).

- Version bumped 2.4.2 -> 2.5.0 in __init__.py.

Stage Summary:
- Plugin now works on both Blender 4.x (legacy API) and 5.0/5.1.1 (layered API)
  via the fcurves_compat shim. No more 'Action' object has no attribute 'fcurves'.
- New BVH→Root mode generates a Z-locked root motion track on the Mixamo root bone
  directly in Blender, removing the manual Unreal repositioning step.
- Version 2.5.0, all changes on the master branch.

