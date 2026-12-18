---
name: sketchup-modeling
description: Create, revise, and verify editable SketchUp SKP models when the user asks for SketchUp or SU modeling, editing, grouping, compatibility, or handoff. Use architectural-design and interior-design for design decisions.
---

# SketchUp modeling

When resuming a local revision or extracting a cutaway, consult [modeling practice](../../references/modeling-practice.md).

Use [SketchUp component control](../sketchup-component-system/SKILL.md) when an edit affects a host, neighboring components, clearances, or more than one instance.

## Select an execution route

- Identify the exact source SKP and required recipient version. Record the active document path, relevant scenes, units, axes, tags, and component hierarchy. Match the active branch to the user’s target. Duplicate names can exist in hidden archives.
- Use an existing and verified native SketchUp tool or Ruby extension when it exposes the required document operations. Read the actual tool schema and confirm Document Title and path with a harmless read before any write. Serialize mutations to the document. A running extension or open console is connection evidence only.
- For offline revisions use an available SketchUp C API supported by the installed version. Load the complete source, resolve the target parent and its world transform, apply the change in parent-local coordinates, save a controlled copy, then reopen it. Check units at the boundary; SketchUp APIs use internal inches even in metric documents. Fall back to a supported import or desktop route if required features cannot be preserved.
- In live Ruby, wrap related changes in one SketchUp model operation and abort it on failure. Never apply a global edit to a component definition if only one instance should change. Give the changed instance its own definition when needed. Verify completion before retrying a timed-out write.

## Create manageable geometry

Group independent site or building objects and use components for intentionally repeated parts. Give logical assemblies stable names and preserve editable geometry inside. Assign visibility tags to groups and component instances, leaving raw edges and faces Untagged. Retain parent transforms, front-face orientation, relevant openings and level alignment. Check contact with supporting faces, coplanar overlap, stray edges and solid closure where required. Keep harmless triangulation hidden only when it is geometrically coplanar.

## Verify a saved handoff

Reopen the new SKP. Check the requested version, target assembly, tags, scenes, section planes, materials, and selected geometry against the source and change list. Verify local XY and elevations on representative objects. For imports or datums check at least three distributed non-collinear points. For file-based scripts compare protected source hashes and inspect saved scene visibility, since runtime or API success does not test the result in the user's viewport. Report SDK and SketchUp application checks separately. See [delivery and recovery](../../references/delivery-and-recovery.md) for conflicts and reversible handoff.
