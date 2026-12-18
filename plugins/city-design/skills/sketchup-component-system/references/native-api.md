# Native API choices and verification

Status labels: `documented_not_tested` (official docs describe capability; no local execution in this delivery), `locally_verified` only after recorded local test on exact version. Current docs can include APIs introduced after 2025: check per-method introduction, actual installed build/headers, license and platform. No third-party GitHub dependency recommended for V1.

| Capability | Candidate | Status and boundary |
|---|---|---|
| Read SKP | C API SUModelCreateFromFileWithStatus, SUModelGetNumScenes and scene access | verify on the actual model; inspect load status and all SUResult, release owned objects |
| Object lookup | Ruby Entity#persistent_id, Model#find_entity_by_persistent_id, InstancePath#persistent_id_path / #transformation, Model#instance_path_from_pid_path | documented_not_tested; path per occurrence, not durable across replacement |
| Shared geometry | Group/ComponentInstance#make_unique, definition/instances, explicit Entities | documented_not_tested; isolate ancestors too, check locked instances and references |
| Visibility/scene | Model#drawing_element_visible?, Page state/flags, camera, tag/hidden settings | documented_not_tested; current visibility not occlusion or active lifecycle; preserve and compare relevant scenes |
| Native edit | Entities add_face/add_group, Face#pushpull, explicit transforms; intersect_with as edge generation only | documented_not_tested; confirm methods and coordinate frames, use scratch copies for diagnostics |
| Solid booleans | Group/ComponentInstance solid methods where edition allows | documented_not_tested; only valid solids, may mutate operands/lose metadata, containment and coplanar checks separate |
| Undo | Model#start_operation/#commit_operation/#abort_operation | documented_not_tested; nontransparent nonnested, avoid editing context changes inside operation |
| Save and reopen | Model#save/save_copy; C API SUModelSaveToFile (candidate only) | documented_not_tested; Ruby save to explicit copy preferred, verify desktop and independent readback; use C writes when required model data survives a verified round-trip |

Official references (documentation checked for design, not execution):
- Ruby Model: https://ruby.sketchup.com/Sketchup/Model.html
- Entity: https://ruby.sketchup.com/Sketchup/Entity.html
- InstancePath: https://ruby.sketchup.com/Sketchup/InstancePath.html
- Group: https://ruby.sketchup.com/Sketchup/Group.html
- ComponentInstance: https://ruby.sketchup.com/Sketchup/ComponentInstance.html
- Page: https://ruby.sketchup.com/Sketchup/Page.html
- Entities: https://ruby.sketchup.com/Sketchup/Entities.html
- C API Model: https://extensions.sketchup.com/developers/sketchup_c_api/sketchup/struct_s_u_model_ref.html
- SketchUp Tags: https://help.sketchup.com/en/sketchup/controlling-visibility-tags

Record the native platform, build and license if relevant. Ruby extension executes inside desktop on supported Windows/macOS; C SDK offline uses actual installed SDK build and native library architecture, not inferred from machine. These are official API references, not third-party OSS license claims. Check Trimble SDK terms and local redistribution requirements before shipping binary. No external repository included or executed.

## Disposable smoke test fixture

Build tiny native SKP with two occurrences of a parent component, each containing shared door and copied group, one hidden historical branch, two differing scenes, a slab opening and open glass. Read C and Ruby, compare full-path geometry, units and world coords; change only one child through necessary ancestor isolation; verify other instance unaffected. Add attributes and simulate copy collision. Test nontransparent operation failure/abort, save copy/reopen, camera/tag/section/texture and native edit, repeat no-op. If C writer considered, separately copy round-trip and compare exact semantics, including unsupported features; don't infer safe writes from reads. Record hashes, actual API availability, all return codes and screenshots. Validate a previously unused write route on a controlled copy before adopting it.
