# MCP Tool Schemas — Rhino Agent Planning Reference

This file defines tool-call schemas for AI agents operating on Rhino/Grasshopper
via MCP (Model Context Protocol) servers. Use these when the user asks for tool
schemas, agent planning, or state validation.

---

## Design Principles

1. **State-first**: Always inspect before modifying (`get_doc_state` / `get_gh_state`)
2. **Verify-after**: Check geometry validity after every creation/modification
3. **Non-destructive**: Create on `AI_work_[timestamp]` layer unless told otherwise
4. **Timeout**: All GH solves must have a timeout
5. **Type-safe**: All inputs/outputs have explicit types

---

## Tool: get_doc_state

```json
{
  "name": "get_doc_state",
  "description": "Returns snapshot of active Rhino document: objects, layers, units, tolerances.",
  "inputs": {},
  "outputs": {
    "objects": "Array<{id: GUID, type: string, layer: string, bbox: BoundingBox}>",
    "layers": "Array<{name: string, visible: boolean, color: string}>",
    "units": "string",
    "absolute_tolerance": "number",
    "angle_tolerance": "number"
  },
  "constraints": ["Read-only. Call before any geometry operation."]
}
```

## Tool: create_geometry

```json
{
  "name": "create_geometry",
  "description": "Creates geometry in the Rhino document.",
  "inputs": {
    "type": "point | line | polyline | arc | circle | nurbs_curve | extrusion | loft | sweep | revolve | box | sphere | cylinder | subd_from_mesh",
    "parameters": "object (type-specific)",
    "layer": "string? (default: AI_work_[timestamp])",
    "name": "string?"
  },
  "outputs": {
    "object_id": "GUID",
    "is_valid": "boolean",
    "bbox": "BoundingBox"
  },
  "constraints": [
    "Coordinates must respect document units.",
    "BReps checked via IsValid before returning.",
    "On failure, returns error with reason."
  ]
}
```

## Tool: transform_object

```json
{
  "name": "transform_object",
  "description": "Applies transformation: move, rotate, scale, mirror, array.",
  "inputs": {
    "object_ids": "Array<GUID>",
    "operation": "move | rotate | scale | mirror | array_linear | array_polar",
    "parameters": "object (operation-specific)",
    "copy": "boolean"
  },
  "outputs": {
    "result_ids": "Array<GUID>",
    "success": "boolean"
  }
}
```

## Tool: modify_geometry

```json
{
  "name": "modify_geometry",
  "description": "Boolean and modification operations on BReps.",
  "inputs": {
    "operation": "boolean_union | boolean_difference | boolean_intersection | offset_surface | fillet_edge | shell | cap",
    "primary_ids": "Array<GUID>",
    "secondary_ids": "Array<GUID>?",
    "parameters": "object (operation-specific)"
  },
  "outputs": {
    "result_ids": "Array<GUID>",
    "success": "boolean",
    "warnings": "Array<string>"
  },
  "constraints": [
    "Booleans require closed valid BReps.",
    "Call get_doc_state() after to confirm validity."
  ]
}
```

## Tool: query_object

```json
{
  "name": "query_object",
  "description": "Returns detailed properties of a specific object.",
  "inputs": {
    "object_id": "GUID",
    "analyses": "Array<area | volume | centroid | validity | bbox | edge_count | face_count>"
  },
  "outputs": {
    "type": "string",
    "layer": "string",
    "is_valid": "boolean",
    "area": "number?",
    "volume": "number?",
    "centroid": "[x,y,z]?"
  }
}
```

---

## Grasshopper Tools

## Tool: get_gh_state

```json
{
  "name": "get_gh_state",
  "description": "Returns snapshot of active GH document: components, wires, errors.",
  "inputs": {
    "include_values": "boolean",
    "include_errors": "boolean"
  },
  "outputs": {
    "components": "Array<GH_ComponentState>",
    "wires": "Array<{from: string, to: string}>",
    "solution_state": "idle | solving | error",
    "error_count": "number"
  },
  "constraints": ["Read-only. Call after any modification."]
}
```

## Tool: gh_add_component

```json
{
  "name": "gh_add_component",
  "description": "Adds a GH component to the canvas.",
  "inputs": {
    "component_type": "string (name or fully qualified type)",
    "position": "[x, y]",
    "nickname": "string?"
  },
  "outputs": {
    "component_id": "GUID",
    "inputs": "Array<{name, type_hint, access}>",
    "outputs": "Array<{name, type_hint}>"
  }
}
```

## Tool: gh_connect

```json
{
  "name": "gh_connect",
  "description": "Creates a wire between component output and input.",
  "inputs": {
    "from_component_id": "GUID",
    "from_output": "string",
    "to_component_id": "GUID",
    "to_input": "string",
    "replace_existing": "boolean"
  },
  "outputs": {
    "success": "boolean",
    "type_coercion_applied": "boolean",
    "error": "string?"
  },
  "constraints": [
    "After connecting, call get_gh_state(include_errors=true) to check cascading errors."
  ]
}
```

## Tool: gh_set_param_value

```json
{
  "name": "gh_set_param_value",
  "description": "Sets persistent value of a GH parameter (slider, panel, etc.).",
  "inputs": {
    "component_id": "GUID",
    "param_name": "string",
    "value": "any"
  },
  "outputs": {
    "success": "boolean",
    "previous_value": "any"
  },
  "constraints": ["Slider values must be within [min, max] range."]
}
```

## Tool: gh_create_script_component

```json
{
  "name": "gh_create_script_component",
  "description": "Creates a Python 3 or C# script component with code.",
  "inputs": {
    "language": "python3 | csharp",
    "code": "string",
    "inputs": "Array<{name, type_hint, access}>",
    "outputs": "Array<{name, type_hint}>",
    "position": "[x, y]",
    "nickname": "string?"
  },
  "outputs": {
    "component_id": "GUID",
    "parse_errors": "Array<string>"
  },
  "constraints": [
    "Python 3 is default for Rhino 8.",
    "Avoid heavy compute — prefer smaller connected components."
  ]
}
```

## Tool: gh_solve_document

```json
{
  "name": "gh_solve_document",
  "description": "Triggers full GH recompute and returns results.",
  "inputs": {
    "capture_outputs": "Array<{component_id, output_name}>?",
    "timeout_ms": "number (default 10000, max 15000)"
  },
  "outputs": {
    "solution_state": "solved | error | timeout",
    "duration_ms": "number",
    "errors": "Array<{component_id, message}>",
    "captured_values": "Array<{component_id, output_name, value}>"
  },
  "constraints": [
    "Always provide timeout.",
    "3+ error components = halt and diagnose before continuing."
  ]
}
```

---

## Agent Planning Protocol

### Routing Decision
```
Is the task static geometry with no parameters?
  YES > Rhino Tool Layer only
  NO  > Is it parametric, constraint-driven, or reusable?
    YES > Grasshopper Tool Layer
          Needs Rhino geometry as input?
            YES > Rhino first, pass IDs to GH
            NO  > GH only
    UNCLEAR > Ask: "Parametric GH (live) or direct Rhino (static)?"
```

### GH Graph Planning
Before emitting tool calls, produce a plan:
1. Identify data sources (geometry inputs, sliders, toggles)
2. List transformations in dependency order
3. Identify outputs (geometry to bake, values to capture)
4. Map each step to: gh_add_component > gh_connect > gh_set_param_value
5. Identify where gh_configure_param is needed (data tree access)
6. Schedule gh_solve_document at end with capture on key outputs

### Verification Protocol
After every operation:
- **Rhino ops**: `query_object(id, ["validity", "area"])` to confirm valid geometry
- **GH connections**: `get_gh_state(include_errors=true)` to check for new errors
- **After solve**: Check error count; if 3+ errors, halt and diagnose
