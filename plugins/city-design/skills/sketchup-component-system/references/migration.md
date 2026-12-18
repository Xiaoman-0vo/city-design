# Progressive migration and release

## Baseline and read-only inventory

1. Locate the source SKP, applicable drawings and registration artifacts, draft geometry, design brief, and relevant screenshots. Actual paths, hashes, versions and dimensions pending site check. Freeze source byte-for-byte; backup separate copy. Record OS, SketchUp build/license, C SDK version and load status. Record root and selected editing path, units, model/world origin, materials, tag/tag folders, section planes, camera, scene order/names/IDs and flags. Verify the saved scene set and flags. Preserve selected scene, current camera, visibility, rendering options and active edit context as needed.
2. Traverse ALL occurrences (not only visible or unique definitions), including nested groups, component instances, hidden, locked, historic branches. Separately inventory each definition once and dependency/fanout. Record accumulated transforms, world bounds, native parent path, entity types, material refs, hidden/tag state. Cache definition geometry/signatures; avoid quadratic global face-pair checks, use spatial index and per-zone filtering. Scene matrix with original use flags; for current view Ruby visibility API plus ancestor tag/folder/hidden states. Snapshot each scene on a diagnostic copy, restore afterward; visibility doesn't test occlusion or passage. If C cannot capture some states, use Ruby/UI.
3. Build branch candidates by provenance, native ancestry, explicit user approval, geometry fingerprints, scene usage and revision clues. Current visibility or same name insufficient. Active/historic/unknown classifications audited per occurrence; history may deliberately appear in one scene. Unknown blocks edits to that closure. Map semantic owner without moving raw groups initially. Record frozen object paths and shared definition impact; compare protected snapshots after every commit.

## Preservation decisions

| Family | Keep | Logical reassignment | Local replacement | Rebuild only if |
|---|---|---|---|---|
| Ground/landscape | verified boundaries and surfaces | misowned patch with correct geometry | overlapping segment/curb patch | topology or z controls cannot be recovered |
| Structure/core/slab | approved host geometry | wrong zone metadata | local opening with authorization | unsafe/unrecoverable host geometry, approved redesign |
| Stairs/bridge/rails | correct endpoints/path | owner mismatch | endpoint/rail/host bay adjustment | geometry cannot meet approved endpoints and clearance |
| Wall/facade/glass | correct module/material | wrong building/layer role | local bay, panel or door void | irrecoverable topology/module within approved scope |
| Interior | existing valid layout | wrong level/source | conflicting wall/door/furniture | draft geometry unsuitable or new approved layout |
| History/context | retain archived evidence | classify/map | none by default | never during pilot; explicit scope only |

## Gates and parallelism

- G0 baseline+inventory (0.5–1 person-day planning range; depends on traversal, scene comparisons, unique definitions and storage). Parallel read-only scene audit, PDF calibration verification, branch lineage; no writes.
- G1 semantic/active/level freeze (0.5–1 person-day; depends G0, user evidence). Parallel read-only pilot candidate selection after relevant closure resolves. Build approved active map, zones, frozen set and ID plan.
- G2 capability smoke test on disposable mini-SKP (0.25–0.5 day; may parallel G0): groups/instances, nested shared paths, unique, attribute/PID persistence, transaction abort, save/reopen, scene flags, repeated run. The larger file needs its own reopen check.
- G3 pilots: ground (0.5–1 day), external stair (1–2), interior door (1–2). Estimates are person-days, not measured runtime; one segment/bay/room only, assume resolved source, no structural redesign. Dependencies G0/G1/G2, relevant control inputs; if stair and interior overlap, stair first, then re-read interior. Parallel diagnosis allowed; one writer, serial commits and revalidation against latest saved revision. Use the interface cases in the acceptance matrix.
- G4 promote by system only after all required pilot evidence: ground and active mappings; building/slab/zone/connection interfaces; facade; room/interior; remaining cross-checks. No estimate for whole-model implementation until pilot metrics and counts are available. Use actual candidate counts, manual triage time, apply/reopen latency, failures and rework to forecast.
- G5 release: independent readback, desktop and design signoff, full scene regression, protected scope diff, repeated apply no-op. Unresolved structural/code issues stay visible.

## Revision transaction

One writer lock. `Project_source.skp` immutable; `Project_SCIS_R000_baseline.skp`, `...R001_ground.skp`, `...R002_stair.skp`, `...R003_interior.skp` examples; actual order documented. Each predecessor hashed and reopenable, each plan binds base hash and read/write/protect sets. Dry-run produces expected counts/diffs. Explicit native owner entities; no arbitrary active_path edits inside transaction. Use nontransparent Ruby operation, no nesting; exception -> abort, verify rollback or discard copy. Geometry diff before save; preserve scene camera and non-target visibility, reconcile replacements to approved scene memberships. Save candidate, reopen independently, check matching metadata and hashes, publish manifest only after pass. On failure keep candidate diagnostic only, restore predecessor; do not rely on undo after save. Avoid cleanup/purge of legacy until separate approval. Optional indexes can be regenerated from saved SKP + approved external state. This is planning specification, not an implemented script.
