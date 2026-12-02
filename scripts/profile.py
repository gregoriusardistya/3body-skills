"""profile.py - the owner's choices (folders, template, title block, design alternative) in ONE file
outside the plugin. Default ~/.3body/profile.json; env THREEBODY_PROFILE overrides the path.

    py -3 profile.py assets_root output_root        -> JSON {key: value}
Exit 2 with {"ok": false, "missing": [...], "question": "..."} when a key has no value:
ask the user, then add the answer to the profile file. Skills never hold these values."""
import json
import os
import sys
from pathlib import Path

QUESTIONS = {
    "assets_root": "Which folder (absolute path) holds your template, textures, entourage, hatch .pat files and fonts?",
    "output_root": "Which folder (absolute path) should receive the drawings and exports?",
    "template": "Which template file (path under assets_root) should sheets use?",
    "kop": "Which title block (kop) standard should sheets use?",
    "design_alternative": "Which design alternative (model layer set) should the drawings show?",
    "faraday_root": "Which folder (absolute path) holds the Faraday CLI (cli.mjs)?",
}


def profile_path():
    return Path(os.environ.get("THREEBODY_PROFILE") or Path.home() / ".3body" / "profile.json")


def load():
    try:
        data = json.loads(profile_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def get(keys):
    """{key: value}; KeyError(list of missing keys) when a key is unknown or empty."""
    data = load()
    missing = [k for k in keys if k not in QUESTIONS or not str(data.get(k) or "").strip()]
    if missing:
        raise KeyError(missing)
    return {k: data[k] for k in keys}


def main(argv):
    keys = argv or list(QUESTIONS)
    try:
        print(json.dumps(get(keys), ensure_ascii=False))
        return 0
    except KeyError as e:
        missing = e.args[0]
        asks = " ".join(QUESTIONS.get(k, f"{k} is not a profile key (keys: {', '.join(QUESTIONS)}).") for k in missing)
        print(json.dumps({"ok": False, "missing": missing, "profile": str(profile_path()),
                          "question": f"{asks} Add the answer to {profile_path()}?"}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
