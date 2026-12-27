"""Comprovacions de tot el repo: els scripts compilen, estan documentats i no hi ha res que no hagi de ser públic."""
import py_compile, re, subprocess
from pathlib import Path
import pytest

ARREL = Path(__file__).resolve().parent.parent
SCRIPTS = sorted((ARREL / "scripts").glob("*.py"))


@pytest.mark.parametrize("f", SCRIPTS, ids=lambda f: f.name)
def test_compila_i_te_descripcio(f):
    py_compile.compile(str(f), doraise=True)
    text = f.read_text()
    assert re.match(r'(#![^\n]*\n)?\s*"""', text), f"{f.name}: falta la descripció (docstring) al principi"


def test_cada_workflow_crida_scripts_que_existeixen():
    for wf in (ARREL / ".github" / "workflows").glob("*.yml"):
        for s in re.findall(r"scripts/([\w/]+\.py)", wf.read_text()):
            assert (ARREL / "scripts" / s).exists(), f"{wf.name} crida scripts/{s}, que no existeix"


def test_res_privat_al_repo():
    """Noms de projectes interns i dades privades d'intervencions no poden ser al repo públic."""
    fitxers = subprocess.run(["git", "ls-files"], cwd=ARREL, capture_output=True, text=True).stdout.split()
    # ONOFRE en majúscules (hi ha carrers "d'Onofre ..." a les dades d'OSM, que sí que poden ser-hi)
    prohibit = re.compile(r"\bONOFRE\b|\b[Gg][Rr][Aa][Ff] de [Bb]ombers\b|intervencions_aigua")
    for nom in fitxers:
        p = ARREL / nom
        if p.suffix in (".py", ".md", ".html", ".js", ".yml", ".json", ".txt", ".csv") and p.stat().st_size < 5e6:
            if p == Path(__file__):
                continue
            assert not prohibit.search(p.read_text(errors="ignore")), f"{nom}: conté una referència privada"
