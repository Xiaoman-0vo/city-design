# 对象、类型、出现路径及坐标索引

## 1. 逻辑树（不是强制移动现有几何）

```
PROJECT
  CONTROL: project frame, boundary, datum, interface control lines
  SITE: roads, sidewalks, curbs, pavement, green, planting, water, terrain, site entrances
  PLOT_A / PLOT_B
    BUILDING
      LEVEL: logical storey
        ZONE: actual elevation / slab support
          STRUCTURE: columns, core segments, slabs, structural walls
          ENCLOSURE: walls, local curtain modules, glass, doors/windows, openings
          INTERIOR: partitions, finishes, furniture, equipment
      VERTICAL: cross-level stairs, intermediate landings, railings, continuous core
      ENVELOPE: cross-level facade, continuous modules
    PLOT_CONNECTIONS: stairs/bridges owned by plot
  UNDERGROUND: shared basement, circulation, commercial rooms, actual zones
  CONNECTIONS: inter-building/plot bridges, independent stairs, shared entry assembly
  PROTECTED: references to assemblies explicitly protected by the brief
  CONTEXT: urban background
  LEGACY: logical mappings to historic branches; do not move all old geometry here
  QA: transient diagnostic geometry only
```

Each physical object has one owner. A bridge belongs to one connection assembly; both endpoint buildings reference it. Building door/frame belongs to wall or facade host, external landing to the selected site/building owner. Stair owns flights and intermediate landings; actual slab owns opening; railings belong to stair/bridge/slab according to support. Opening is a real void of host geometry and a semantic record (`geometry_kind: void`), not a second solid. Core/facade spanning floors can be building-owned with multi-zone references. Logical owner and native parent are separate fields; existing physical nesting may remain in place.

## 2. SU mechanisms

Group isolates location-specific geometry. Definition stores reusable type; instance stores placement, transform, role and identity. Raw newly created edges/faces Untagged; tags control visibility only. Scenes preserve camera/style/section/visibility according to flags, not version state. Attributes dictionary `CityDesign.SCIS`: schema_version, project_id, object_id, role, lifecycle, source_ref, revision; type_id on reusable definitions. Interface IDs may be stored as JSON string or supported typed values. External index holds heavy geometry/relations/scene matrix. No custom metadata on every raw face unless needed for explicit face anchors.

Standard door leaf, window, standard module, furniture, tree, light and railing segment may repeat; host walls, actual openings, special stairs, sloping surface patches and one-off facade panels are position-specific. Local change to transform or instance metadata need not alter definition. For local definition change check ALL occurrence paths and make shared ancestors unique outer-to-inner; re-resolve after every copy. Copied groups can share definitions. A shared leaf instance inside a shared definition occurs multiple times; do not assign the same business UUID to all occurrences. Use external occurrence mapping keyed by ancestor business IDs/native path + local slot until managed host isolation. Separate `definition_type_id`, definition-local `slot_id`, and physical occurrence `object_id`. Do not mutate shared definitions merely to write per-occurrence attributes. Definition-wide edits require explicit type-wide authorization and count all affected instances.

## 3. Identity contract

- `project_id` stable across revision lineage; independent fork gets new project ID or explicit branch namespace. `revision_id` unique per artifact and source hash; file hash computed after save. `object_id` UUID (or approved project-scoped equivalent); human `code` may change. `type_id` separate. `geometry_kind`: group/instance/void/control/surface/legacy_mapping.
- Current path: file hash/revision, full persistent ID path, entity PID, native parent/definition PID, session entityID diagnostic only. Native PID persists across sessions for supported entities, but may change with rebuilding, grouping, copying and uniquing; not cross-file proof of identity. Model GUID is not stable business project identity. C API refs are in-process handles, never persist.
- Lookup: match project/revision/hash; consult object UUID and full path; validate type, parent, current transform, lifecycle and fingerprint; ambiguous/missing -> search by previous mapping + source/geometry + spatial neighbors, require unique evidence or review. Rebuild external index on mismatch; no name-only selection.
- Save/Save As preserves business IDs for same lineage; re-read all affected paths. Copy into new position assigns new occurrence UUID (`derived_from`). Copied attribute duplicates detected globally; do not auto-select original based solely on numeric PID. Same functional object replacement preserves ID and records old/new paths, geometry revision and tombstones; split/merge new IDs with `supersedes` list. Reparent retaining world coordinates: `T_new_local = inverse(T_new_parent_world) * T_old_world`; validate axes, normals, bounds, materials and scene behavior. Prefer logical reassignment before physical reparent.
- Re-run: plan key = base revision or accepted postcondition + target object ID + interface ID + intent hash + rule version; apply only if preconditions still hold. If target state already satisfied, return no-op. If old source or geometry differs unexpectedly, conflict, not append. Two phases: save candidate then read back/reconcile journal/index with saved file hash. Publish manifest only after gate; crash recovery from immutable predecessor.

## 4. Coordinate and level contract

SketchUp geometry uses internal inches; index lengths in mm, matrices explicitly tagged, no double conversion (25.4 mm/in). Record `project_world` as fixed model-space origin and axes, including georef info if relevant; preserve the agreed origin. For occurrence: `T_world = T_parent_world * T_local`; points transformed in full order; inverse transform for native local writing. Record mirrors/nonuniform scale/shear/singular transforms; singular blocks edits, nonuniform/mirror requires verification and correct normal orientation. World AABB from all transformed corners or actual vertices; do not retransform bounds already in parent coordinates. Store matrix convention (row-major serialized 4×4, column-vector math), units for translation, and conversion adapter.

Logical level + zone identifies actual support. `z_structural`, `z_finish`, `slab_bottom`, slope field or surface ID, `z_range` and actual polygon. Unknown null, not zero. PDF source per page: SHA-256, crop/rotation/unit, transform to world XY (and model axes), anchors/residuals and verified status. Each plan sheet uses its own calibration; map XY then bind to actual slab/zone and read z. Split lines crossing zones; roof/open void must not receive room walls unless intended. Do not apply one global floor z. Keep old alignment results as inputs; verify file locations and anchors.

## 5. State and source

`lifecycle`: active/historical/candidate/unknown/retired. `design_state`: existing/proposed/provisional/superseded. `edit_policy`: editable/read_only/frozen. `verification`: pending_site_check/pending_design_check/pending_code_check/verified. Separate these fields from visibility (per-scene and current view) and QA results. Source has native baseline, source object path, drawing/page/line identifiers, design intent, revision and approval record. Fingerprints: normalized geometry/local transform/material/topology plus world position and definition fanout; compare with documented algorithm and tolerances; geometry hash is candidate matching, not semantic ID. Preserve hidden/archived geometry for review.

Templates contain null placeholders. No example ID or alias is an actual sample model identifier. See `../templates/object-record.json`, `../examples/interface-records.yaml`.
