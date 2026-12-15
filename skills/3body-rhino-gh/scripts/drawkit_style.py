"""drawkit hatch styles: the user's .pat files, section styles per layer, material hatches."""
import sys
from pathlib import Path

import docstd
from drawkit_rhino import _port, _spec

PLUGIN = Path(__file__).resolve().parents[3]


def _pattern_file(assets, entry):
    if str(assets["root"]) == "builtin":
        return None
    root = Path(assets["root"]).resolve()
    listed = assets.get("pat", [])
    pat = entry.get("pat")
    if pat not in listed:
        raise ValueError(f'each style needs a "pat" listed in spec assets.pat {listed}; got {pat!r}')
    path = (root / pat).resolve()
    if not path.is_file() or path.is_relative_to(PLUGIN):
        raise ValueError(f"pat file {path} is not a user file (missing, or bundled with the plugin)")
    return str(path)


def section_styles(doc, mapping):
    """mapping: {material layer: {"pattern", "pat", "scale", "rotation" (deg), "boundary" (width factor)}}."""
    port = _port(doc)
    spec = _spec(port)
    sys.path.append(str(PLUGIN / "skills" / "3body-drafter" / "scripts"))
    from assets_intake import resolve_root                      # the one place that asks for assets.root
    resolve_root(spec)
    files = {layer: _pattern_file(spec["assets"], e) for layer, e in mapping.items()}   # all valid first
    for layer, e in mapping.items():
        port.set_section_style(layer, {"hatch": port.hatch_index(e["pattern"], files[layer]),
                                       "scale": e.get("scale", 1.0), "rotation": e.get("rotation", 0.0),
                                       "boundary": e.get("boundary", 2.0)})
    spec.setdefault("section_styles", {}).update(mapping)
    docstd.store_spec(port, spec)


def _material_styles(port, spec, solids, rules, scale):
    """{solid key: hatch style} for the solids spec["materials"] names; every .pat is checked before use."""
    wanted = spec.get("materials", {})
    picked = {}
    for key, items in solids.items():
        layer = key[0]
        names = [*items[0].get("names", []), layer, layer.split("::")[-1]]
        entry = next((wanted[n] for n in names if n and n in wanted), None)
        if entry is not None:
            picked[key] = entry
    if not picked:
        return {}
    sys.path.append(str(PLUGIN / "skills" / "3body-drafter" / "scripts"))
    from assets_intake import KINDS, files as find_files, resolve_root
    root, styles = resolve_root(spec), {}
    pat_by_name = None
    for key, entry in picked.items():
        rule = entry if isinstance(entry, dict) else rules.get(entry)
        if rule is None:
            raise ValueError(f"unknown material class {entry!r}; known: {sorted(rules)}")
        path = (Path(root) / rule["pat"]).resolve()
        if not path.is_file() and str(root) != "builtin":
            if pat_by_name is None:
                pat_by_name = {Path(p).name.lower(): Path(root) / p
                               for p in find_files(Path(root), KINDS["pat"][0], KINDS["pat"][1])}
            path = pat_by_name.get(Path(rule["pat"]).name.lower(), path)
        if not path.is_file():
            raise ValueError(f"hatch pattern file {rule['pat']!r} for material {entry!r} is missing under {root}")
        styles[key] = (rule, str(path))
    unit = port.unit_mm()       # paper_unit_mm: paper length of one pattern unit, the same at any scale
    return {key: {"hatch": port.hatch_index(rule["pattern"], path), "rotation": rule.get("rotation", 0.0),
                  "scale": rule["paper_unit_mm"] * scale / unit} for key, (rule, path) in styles.items()}
