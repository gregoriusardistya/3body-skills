"""MCP server '3body-blender' (stdio). It talks to the open Blender through the local bridge.

Usage (started by the plugin's .mcp.json:  uv run --no-project --with "mcp<2" python blender_mcp.py)
Tools: blender_launch, blender_run, blender_scene, blender_screenshot, blender_render."""
import json
import sys
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:2] in (["-h"], ["--help"]):
    print(__doc__)
    sys.exit(0)
sys.dont_write_bytecode = True  # no cache files in the skill folder
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_client as bc  # noqa: E402
import blender_engine as be  # noqa: E402
from mcp.server.fastmcp import FastMCP  # noqa: E402

mcp = FastMCP("3body-blender")

SCENE = """
import bpy
s = bpy.context.scene
result = {"file": bpy.data.filepath, "engine": s.render.engine, "frame": [s.render.resolution_x, s.render.resolution_y],
          "camera": s.camera.name if s.camera else None, "objects": len(s.objects),
          "collections": [c.name for c in bpy.data.collections][:60]}
"""

SHOT = """
import bpy
area = max((a for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D'),
           key=lambda a: a.width * a.height)
with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=area):
    bpy.ops.screen.screenshot_area(filepath=PATH)
result = PATH
"""


def _call(code):
    r = bc.send(code)
    return json.dumps(r, ensure_ascii=False)


@mcp.tool()
def blender_launch() -> str:
    """Open Blender with its interface and the bridge, if it is not open. The user sees this Blender."""
    return "ready" if bc.launch() else "Blender did not start the bridge; see its console"


@mcp.tool()
def blender_run(code: str) -> str:
    """Run Python in the open Blender (bpy is loaded). Set `result` to return a value."""
    return _call(code)


@mcp.tool()
def blender_scene() -> str:
    """Summary of the open scene: file, engine, resolution, camera, object count, collections."""
    return _call(SCENE)


@mcp.tool()
def blender_screenshot(path: str) -> str:
    """Save the largest 3D viewport as a PNG at path, to check the work."""
    return _call(f"PATH = {path!r}\n" + SHOT)


@mcp.tool()
def blender_render(spec_path: str, wait: bool = True) -> str:
    """Render a checked render_spec.json with backend_blender; the render window shows the progress.
    wait=true (default): wait here until every view is done (max 15 min) and return one short JSON trace:
    device, samples, seconds, image paths, look numbers, blocked share, reused_import, warnings.
    Do not poll after it. wait=false: return when the first view starts."""
    if not wait:
        return _call(bc.render_code(spec_path))
    return json.dumps(be.render_wait(spec_path, bc.send, bc.render_code(spec_path)), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
