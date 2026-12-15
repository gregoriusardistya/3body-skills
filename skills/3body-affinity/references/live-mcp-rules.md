# Live Affinity MCP Safety Rules

Read this file alongside `SKILL.md` whenever editing an open `.af` document through the Affinity MCP server.

1. **Preamble gate:** Always read the Affinity SDK `preamble` documentation topic in a separate prior step before calling `execute_script`, and re-read it after every context compaction. Never call `execute_script` in parallel.
2. **One spread per heavy call:** On large multi-page documents, mutate at most one spread per `execute_script`, then call `doc.save()` and confirm `doc.isDirty === false`.
3. **Active-document integrity:** Always leave the real master `.af` saved and open. If Affinity's export cache returns stale tiles after bulk edits, save, close, and reopen the master `.af` directly. Never leave a scratch or test `.af` copy open as the active document.
4. **Dynamic layer stack check:** Inspect actual layer names and bottom-to-top stacking order on the active spread before inserting nodes. Do not hardcode legacy layer names if the document uses renamed or localized layers, and verify raster overlays stay below linework while text stays on top.
5. **Safe group targeting:** Hide or replace superseded content by explicit group `userDescription` that your own scripts created, never by generic object type + bounding box (which can accidentally hide title stamps or manual owner edits).
6. **Orientation on rotated sheets:** When turning sideways legends, room lists, or scale bars upright on vertical-drawing sheets, explicitly exclude the side title strip if the sheet standard keeps titles rotated.
7. **Post-edit verification:** Export or render a spread PNG and inspect visually for layer-order inversion, clipping, text overlap, or missing titles before reporting done.
