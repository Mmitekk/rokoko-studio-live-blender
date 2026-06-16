"""
Compatibility layer for the Blender Action API across versions.

Blender 5.0 removed the legacy Action API (`action.fcurves`, `action.groups`,
`action.id_root`). Fcurves now live inside the layered action structure:

    action.layers[0].strips[0].channelbag(slot_handle).fcurves

This module provides drop-in helpers that transparently work on both
Blender < 5.0 (legacy API) and Blender >= 5.0 (layered API). All retargeting
and recording code should use these helpers instead of touching
`action.fcurves` directly.

The helpers auto-create layers/strips/slots as needed so callers can keep the
same code path they used with the legacy API.
"""

import bpy

# Determine once whether we are on the layered (slotted) Action API.
# bpy is always available inside Blender, so this is safe at import time.
_LAYERED = bpy.app.version >= (5, 0, 0)


def is_layered_api():
    """Return True when running on Blender 5.0+ (layered Action API)."""
    return _LAYERED


# ---------------------------------------------------------------------------
# Internal helpers for the layered API
# ---------------------------------------------------------------------------

def _slot_handle(action):
    """Return a usable slot handle for the action.

    If the action already has slots, reuse the first one. Otherwise create a
    new slot (Blender infers the ID type from usage). The returned value is the
    integer handle consumed by ``strip.channelbag(handle)``.
    """
    slots = getattr(action, 'slots', None)
    if slots and len(slots) > 0:
        return slots[0].handle
    # No slot yet — create one. The ID type is inferred on first assignment,
    # but creating the slot explicitly gives us a stable handle immediately.
    new_slot = action.slots.new('OBJECT')  # type is corrected on assignment
    return new_slot.handle


def _get_or_create_layer_and_strip(action):
    """Ensure the action has at least one layer with one strip and return it."""
    if len(action.layers) == 0:
        # Create the base layer (name optional, Blender assigns a default).
        action.layers.new('Base')
    layer = action.layers[0]
    if len(layer.strips) == 0:
        # A new strip spanning the whole timeline; frame range is filled by Blender.
        layer.strips.new(frame_start=0, frame_end=2, name='Base')
    return layer.strips[0]


def _get_or_create_channelbag(action, slot_handle=None):
    """Return the channelbag for ``slot_handle`` on the first strip.

    Auto-creates the layer/strip/slot structure if missing. This mirrors the
    "always writable" behaviour of the legacy ``action.fcurves`` collection.
    """
    strip = _get_or_create_layer_and_strip(action)
    if slot_handle is None:
        slot_handle = _slot_handle(action)
    cb = strip.channelbag(slot_handle)
    if cb is None:
        # The channelbag for this slot does not exist yet on the strip.
        # ``channelbag_insert`` creates it.
        cb = strip.channelbag_insert(slot_handle)
    return cb


# ---------------------------------------------------------------------------
# Public API (version-agnostic)
# ---------------------------------------------------------------------------

def get_action_fcurves(action):
    """Return a plain Python list of all fcurves stored on ``action``.

    On the legacy API this is ``action.fcurves`` materialised into a list.
    On the layered API we walk every layer/strip/channelbag and collect the
    fcurves from all slots.
    """
    if action is None:
        return []

    if not _LAYERED:
        return list(action.fcurves)

    fcurves = []
    for layer in action.layers:
        for strip in layer.strips:
            # ``channelbags`` iterates the channelbags present on this strip.
            for cb in strip.channelbags:
                fcurves.extend(cb.fcurves)
    return fcurves


def iter_action_fcurves(action):
    """Iterate over all fcurves on ``action`` (generator)."""
    if action is None:
        return
    if not _LAYERED:
        for fc in action.fcurves:
            yield fc
        return
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    yield fc


def find_fcurve(action, data_path, index):
    """Find a single fcurve by data_path and array_index, or return None.

    Mirrors the legacy ``action.fcurves.find(data_path=..., index=...)``.
    """
    if action is None:
        return None

    if not _LAYERED:
        return action.fcurves.find(data_path=data_path, index=index)

    for fc in iter_action_fcurves(action):
        if fc.data_path == data_path and fc.array_index == index:
            return fc
    return None


def new_fcurve(action, data_path, index, action_group=None):
    """Create and return a new fcurve on ``action``.

    ``action_group`` is accepted for legacy compatibility. On the layered API
    groups are not exposed the same way, so it is accepted but has no effect.
    """
    if not _LAYERED:
        if action_group is not None:
            return action.fcurves.new(data_path=data_path, index=index,
                                      action_group=action_group)
        return action.fcurves.new(data_path=data_path, index=index)

    cb = _get_or_create_channelbag(action)
    return cb.fcurves.new(data_path=data_path, index=index)


def remove_fcurve(action, fcurve):
    """Remove ``fcurve`` from ``action``.

    Works whether the fcurve lives in the legacy collection or in a channelbag.
    Removing a fcurve that does not belong to the action is a no-op.
    """
    if action is None or fcurve is None:
        return

    if not _LAYERED:
        action.fcurves.remove(fcurve)
        return

    # Locate the owning channelbag collection and remove the fcurve there.
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                if fcurve in cb.fcurves:
                    cb.fcurves.remove(fcurve)
                    return


def fcurves_collection(action):
    """Return the collection object that owns the fcurves for this action.

    On the legacy API this is ``action.fcurves`` (supports .new/.remove/.find).
    On the layered API this is the first strip's channelbag's ``.fcurves`` for
    the active slot. Use this only when you need the live collection object
    (e.g. ``.find(...)``); prefer the module-level helpers otherwise.
    """
    if action is None:
        return None
    if not _LAYERED:
        return action.fcurves
    cb = _get_or_create_channelbag(action)
    return cb.fcurves
