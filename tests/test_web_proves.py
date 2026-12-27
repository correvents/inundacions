"""Web de proves (scripts/web_proves.py): pàgines amb franja, rutes cap a les dades de main i dades pròpies."""
import web_proves


def test_construeix(tmp_path):
    p, m = tmp_path / "proves", tmp_path / "main"
    for d in (p, m):
        (d / "data/ridaura").mkdir(parents=True)
        (d / "data/ridaura/igual.json").write_text("{}")
    (m / "data/ridaura/canvia.json").write_text("[1]")
    (p / "data/ridaura/canvia.json").write_text("[2]")
    (p / "data/ridaura/nou.json").write_text("[3]")
    (p / "index.html").write_text("<html><head></head><body>\n<script>fetch('data/ridaura/igual.json');"
                                  "fetch(`data/${c}/x`)</script></body></html>")
    pag, loc = web_proves.construeix(p, m)
    assert pag == 1 and loc == ["data/ridaura/canvia.json", "data/ridaura/nou.json"]
    t = (m / "proves/index.html").read_text()
    assert "'../data/ridaura/igual.json'" in t and "`../data/${c}/x`" in t
    assert '<script src="proves.js"></script>' in t and "WEB DE PROVES" in t
    assert (m / "proves/data/ridaura/canvia.json").read_text() == "[2]"
    assert not (m / "proves/data/ridaura/igual.json").exists()
    assert "data/ridaura/nou.json" in (m / "proves/proves.js").read_text()
    assert web_proves.reescriu('"config/ridaura.json"') == '"../config/ridaura.json"'
