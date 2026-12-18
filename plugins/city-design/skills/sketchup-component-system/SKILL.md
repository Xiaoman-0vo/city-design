---
name: sketchup-component-system
description: Control SketchUp changes that affect adjacent components, shared definitions, circulation, geometry clashes, or previously approved work. Use to plan the affected scope, verify physical interfaces, and resume revisions from saved records.
---

# SketchUp component and interface control

For actual stair, facade, circulation and room review steps, see [modeling practice](../../references/modeling-practice.md). To screen two measured bridge ends, use the [read-only bridge check](references/bridge.md).

Use this workflow for changes involving stairs and landings, slab openings, walls and doors, curtain walls, ground boundaries, bridges, or furniture near circulation. The native SKP is the geometry source. Keep the change record with the project so a later session can find the latest saved work and continue unresolved checks.

## Choose checks by impact

| Change | Read and verify |
|---|---|
| Isolated material or furnishing with known placement | Identify the target and saved revision. Save a copy and verify the changed object. Check shared definition effects if the object has other instances. |
| Local physical interface | Load the affected object, its host, adjacent geometry and dependent clearances. Inspect their world-space relationship before editing. Reopen the saved revision and repeat the relevant local checks. |
| Shared definitions, several floors, uncertain provenance, migration or formal handoff | Expand the inspection to affected instances, scenes and protected geometry. Use the [migration guide](references/migration.md) for a broad rollout and the [acceptance matrix](references/acceptance.md) for applicable release checks. |

Escalate when the affected set grows or goes across an approved boundary. Use in-model attributes and persistent instance paths when they help identify managed objects. Reuse existing stable IDs and add mappings as needed. A whole-model index is optional.

## Keep changes and checks connected

1. Read the project status and choose the exact saved base. Resolve active and historical occurrences using ancestry, relevant scenes and geometry. Record the target and affected interfaces. Keep the predecessor as a recovery point.
2. In world coordinates, check bounding boxes to locate candidates. Confirm each material conflict with a section, a local surface or solid test, level measurements, or a passage clearance check. Follow the [interface rules](references/interfaces.md). Include intentional contact, stacked construction and scene visibility in the diagnosis. Keep uncertain findings open.
3. Change the smallest authorized set that solves the design problem. A stair edit can affect both landings, the receiving levels, slab and facade openings, the path above the treads and the rail ends. A curb edit can affect the road, planting boundary and accessible entrance. If a definition is shared, inspect its occurrence paths and isolate the targeted instance before editing its geometry where required.
4. After save and reopen, compare the affected areas with the base and inspect protected neighbors if the edit could reach them. Record revision identity, changed objects and location, check result and evidence, and open work. Keep a checkpoint for a connected batch. Templates are optional and the same record can serve as the issue log and handoff.

## Read only what the change requires

- [Object index](references/object-index.md) for repeatable IDs, scene membership and shared definitions.
- [Interface rules](references/interfaces.md) for boundaries, host openings, circulation and furniture.
- [Acceptance](references/acceptance.md) for geometric tests and release evidence. Distinguish file readback, desktop visual review and design approval.
- [Native API notes](references/native-api.md) for evaluating a new tool route. Use [SketchUp modeling](../sketchup-modeling/SKILL.md) for routine native edits and version handoff. Use the architectural and interior design skills for spatial decisions.

The examples and templates describe how to track a change. The skill relies on available SketchUp tools and project-specific checks for actual geometry detection and edits.
