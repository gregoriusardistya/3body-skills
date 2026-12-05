"""S1b 3body-render: lexicon.json schema and the prompt tuner (tune.py)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

SKILL = Path(__file__).resolve().parents[1] / "skills" / "3body-render"
sys.path.insert(0, str(SKILL / "scripts"))
import project as pj  # noqa: E402
import render_spec as rs  # noqa: E402
import tune  # noqa: E402


@pytest.fixture(autouse=True)
def no_user_overlay(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))


@pytest.fixture
def model(tmp_path):
    src = tmp_path / "site.3dm"
    src.write_bytes(b"model v1")
    glb = tmp_path / "_render-3body" / "site.glb"
    glb.parent.mkdir()
    glb.write_bytes(b"glb")
    objs = [("Site::Massa", (x, 0, 0, x + 10, 12, 9)) for x in range(0, 60, 20)]
    probe = pj.build_probe(objs, units="Meters", up="Z", north_deg=0.0, location=None, source=str(src), sha=pj.sha256(src))
    pj.write_probe(glb, probe)
    (glb.parent / "project.json").write_text(json.dumps({"location": {"lat": -6.8, "lon": 107.6}}), encoding="utf-8")
    return glb


@pytest.fixture
def warm_ref(tmp_path):
    img = np.zeros((300, 450, 3), np.uint8)
    img[:120] = [250, 165, 95]
    img[120:] = [205, 150, 100]
    for x0 in (40, 200, 330):
        img[170:250, x0:x0 + 30] = [170, 110, 70]
        img[225:250, x0 + 30:x0 + 120] = [55, 40, 38]
    p = tmp_path / "ref.png"
    Image.fromarray(img).save(p)
    return p


def _f(card, name):
    return card["fields"][name]


def test_lexicon_values_map_to_real_spec_fields():
    lex = json.loads((SKILL / "data" / "lexicon.json").read_text(encoding="utf-8"))
    data = rs.load_data()
    assert lex["words"] and set(lex) <= {"_doc", "words", "mood_rank"}
    for word, sets in lex["words"].items():
        assert word == word.lower() and sets, word
        for field, value in sets.items():
            assert field in tune.FIELDS, (word, field)
            assert tune.check_value(field, value, data) is None, (word, field, value)
    assert set(lex["mood_rank"]) <= set(data["moods"])
    words = set(lex["words"])
    assert {"golden hour", "senja", "overcast", "mendung", "dramatic", "soft", "aerial", "udara", "eye level"} <= words


def test_senja_mendung_tags():
    card = tune.tune("senja mendung")
    assert _f(card, "mood") == {"value": "overcast", "source": "user"}  # weather word ranks over time of day
    assert _f(card, "look.kelvin")["source"] == "user"
    assert _f(card, "purpose") == {"value": "presentation", "source": "default"}
    assert _f(card, "view")["source"] == "default"
    assert "look.sun_elevation_deg" not in card["fields"]  # overcast has no sun
    assert all(f["source"] in tune.SOURCES for f in card["fields"].values())


def test_words_in_english_and_indonesian():
    a, b = tune.tune("Golden hour, aerial, dramatic"), tune.tune("udara, eye level")
    assert _f(a, "mood")["value"] == "golden-hour" and _f(a, "view")["value"] == "aerial"
    assert _f(a, "lens")["source"] == "user"
    assert _f(b, "view")["value"] == "eye"  # the last view word wins


def test_reference_fills_fields_and_user_value_beats_it(warm_ref):
    ref = tune.tune("", reference=warm_ref)
    assert _f(ref, "mood") == {"value": "golden-hour", "source": "reference"}
    assert _f(ref, "look.kelvin")["source"] == "reference"
    user = tune.tune("", reference=warm_ref, values={"mood": "overcast", "look.kelvin": 6000})
    assert _f(user, "mood") == {"value": "overcast", "source": "user"}
    assert _f(user, "look.kelvin") == {"value": 6000, "source": "user"}
    words = tune.tune("mendung", reference=warm_ref)
    assert _f(words, "mood") == {"value": "overcast", "source": "user"}


def test_explicit_value_beats_lexicon_and_bad_value_is_refused():
    assert _f(tune.tune("senja", values={"look.kelvin": 5200}), "look.kelvin")["value"] == 5200
    with pytest.raises(ValueError):
        tune.tune("", values={"mood": "sunrise-on-mars"})
    with pytest.raises(ValueError):
        tune.tune("", values={"camera.fov": 3})


def test_card_with_model_gives_a_valid_spec(model):
    card = tune.tune("senja, eye level, warm", model_path=model)
    assert card["questions"] == []
    assert rs.check(card["spec"]) == []
    assert _f(card, "location")["source"] == "project"
    mood = card["spec"]["mood"]
    over = card["spec"]["project"]["data"]["moods"][mood]
    assert over["sun"]["kelvin"] == _f(card, "look.kelvin")["value"]  # the look field sets the engine value
    cam = card["spec"]["views"][0]["camera"]
    assert cam["source"] == "explicit" and cam["lens_mm"] == 35
    assert abs(cam["eye"][2] - 1.6) < 1e-6  # ground z 0 + eye height
    shot = tune.fm.shots(pj.resolve(model), "presentation", {"views": ["hero"]}, rs.load_data())[0]
    assert cam["eye"] == shot["eye"] and card["spec"]["views"][0]["vertical_correction"]  # framing.shots camera
    assert over["sun"]["azimuth_deg"] == shot["light"]["azimuth_deg"]  # the light sets the engine sun


def test_questions_at_most_three_and_only_for_blocking_fields(tmp_path):
    card = tune.tune("senja")
    assert 1 <= len(card["questions"]) <= 3
    assert any("model" in q for q in card["questions"])
    glb = tmp_path / "bare.glb"
    glb.write_bytes(b"glb")
    card = tune.tune("senja", model_path=glb)  # no probe: the camera cannot be framed
    assert 1 <= len(card["questions"]) <= 3 and any("probe" in q for q in card["questions"])


def test_cli_prints_card(model, capsys):
    assert tune.main(["senja, eye level, warm", "--model", str(model), "--set", "quality=final"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["fields"]["quality"] == {"value": "final", "source": "user"}
    assert out["spec"]["quality"] == "final"


def test_context_layers_from_the_call_frame_the_subject_only(model):
    objs = [("Site::Massa", (0, 0, 0, 20, 12, 9)), ("Kontur", (-200, -200, -5, 220, 210, 30))]
    src = model.parent.parent / "site.3dm"
    pj.write_probe(model, pj.build_probe(objs, units="Meters", up="Z", north_deg=0.0, location=None,
                                         source=str(src), sha=pj.sha256(src)))
    card = tune.tune("eye level", model_path=model, context=["Kontur"])
    assert card["questions"] == [] and rs.check(card["spec"]) == []
    assert card["spec"]["project"]["context"] == ["Kontur"]  # the backend resolves the same roles
    ctx = pj.resolve(model, card["spec"])
    assert ctx["roles"]["Kontur"] == "context" and ctx["subject_box"][3] <= 20
