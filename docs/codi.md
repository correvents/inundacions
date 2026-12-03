# Mapa del codi

Guia per orientar-se al repositori: què fa cada peça, qui la crida, com es prova i on afegir coses noves.
La cadena del sistema (de la pluja als carrers afectats) s'explica a `README.md` i com replicar-la a `docs/replicar.md`.

## Carpetes

| Carpeta | Què hi ha |
|---|---|
| `*.html`, `nav.js`, `fons.js` | Web (GitHub Pages). Només llegeix resultats: Supabase (directe) i fitxers de `data/` |
| `scripts/` | Tot el càlcul en Python (55 scripts). Es criden des de l'arrel del repo: `python3 scripts/x.py ...` |
| `config/` | Paràmetres per conca (`<conca>.json`) i models calibrats (`<conca>_model_*.json`, `<conca>_humitat.json`, `<conca>_zr.json`) |
| `data/` | Resultats lleugers que llegeix la web (`data/<conca>/`, `data/catalunya/`). Els fitxers grans van a GitHub Releases |
| `.github/workflows/` | Un workflow per tasca. Només `vigila.yml` (directe) i `tests.yml` s'executen sols; la resta, a mà |
| `tests/` | Tests automàtics (pytest), sense xarxa ni Supabase |
| `docs/`, `informes/` | Documentació de mètodes i informes de validació |

## La cadena en directe (cada 10 min, `vigila.yml`)

```
aca_aforador.py  → observacions (cabal, nivell, pluja de l'aforador ACA)
radar_conca.py   → pluja_conca font=radar (OPERA per subconca) i radar_punt (radar a cada pluviòmetre)
radar_corregit.py→ pluja_conca font=radar_corregit (radar × factor horari dels pluviòmetres)
previsio.py      → previsions_cabal (aforador, si continua, amb pluja prevista, desembocadura, Fenals) i avisos
```

Mòduls que hi intervenen: `sb.py` (Supabase), `model_cabal.simula` (pluja → cabal), `humitat.ia` (absorció segons els
60 dies anteriors), `episodi.periode_retorn` i `episodi.cabal_racional` (període de retorn, Fenals),
`pluja_prevista.prevista` (nowcast + AROME), `pluvios_propers` (pluviòmetres ACA/XEMA propers).

Si es toca algun d'aquests fitxers, `tests/test_previsio.py` reprodueix la previsió del 4/10/2026 amb les dades desades
i ha de seguir passant.

## Scripts per tema

**Estat**: D = directe (vigila.yml) · W = workflow a mà · M = mòdul que importen altres · L = només a mà (local).

### Dades en directe i previsió
| Script | Què fa | Estat |
|---|---|---|
| `sb.py` | Lectura/escriptura a Supabase (`llegeix`, `llegeix_tot` paginat, `insereix`, `esborra`) | M |
| `aca_aforador.py` | Aforador i pluviòmetre ACA de la conca → `observacions` | D |
| `radar_conca.py` | Radar OPERA per subconca → `pluja_conca` (directe o episodis amb `--des`) | D, W |
| `radar_corregit.py` | Factor horari pluviòmetres/radar → `radar_corregit` | D |
| `pluvios_propers.py` | Pluviòmetres ACA i XEMA a prop i la seva pluja horària | M |
| `previsio.py` | Previsió de cabal i avís de nivell | D |
| `pluja_prevista.py` | Nowcast del radar i AROME HD (Open-Meteo) | M |
| `model_cabal.py` | Model pluja → cabal (llindar + dipòsits no lineals) i calibratge | M, W |
| `humitat.py`, `humitat_dades.py`, `humitat_valida.py` | Absorció inicial segons la pluja de 60 dies: model, dades, validació | M, W |
| `episodi.py` | Període de retorn, mètode racional i animació d'un episodi | M, L |

### Pluja (radar, estacions, Catalunya)
| Script | Què fa | Estat |
|---|---|---|
| `pluja_catalunya.py`, `pluviometres_cat.py`, `correccio_cat.py` | Pluja horària de tot Catalunya, pluviòmetres i correcció | W |
| `radar_graella.py`, `correccio_estacio.py` | Graella de radar d'un episodi i correcció amb XEMA (per a la sim 2D) | W |
| `pluja_xema.py`, `xema_maxims.py` | Sèries XEMA, catàleg d'episodis, màxims anuals | W |
| `calibra_zr.py` | Relació Z-R amb estacions | L |
| `aca_arxiu.py`, `extreu_aforador.py` | Arxiu mensual de l'ACA i extracció per a la web | W, M |
| `valida_pluja_prevista.py` | Validació de la pluja prevista i l'antelació de l'avís | W |

### Terreny precalculat per a tot Catalunya (Releases)
| Script | Què fa | Estat |
|---|---|---|
| `mdt_cat.py`, `met2_cat.py` | MDT 5 m i MET 2 m / 1 m per conca | W |
| `mapa_conques.py`, `conques_web.py` | Conques de Catalunya (265 i 711) i capa per a la web | W, L |
| `cobertes.py`, `sols.py` | Cobertes del sòl ICGC i grups hidrològics | W, M |
| `cadastre.py`, `cadastre_cat.py`, `planta_baixa.py`, `diposit.py` | Edificis, soterranis, ús de la planta baixa, edificis com a dipòsit | W, M |
| `passos_cat.py`, `obres_cat.py`, `arrossegalls.py`, `passos_2d.py` | Passos sota vies, secció real, arrossegalls, passos a la sim 2D | W, M |
| `clavegueram_cat.py` | Capacitat estimada del clavegueram per subconca | W, M |
| `estrenyiments.py`, `cabal_base.py` | Trams de llera que desborden primer; cabal base dels rius | W |
| `relleu.py`, `graella_web.py` | Relleu fi d'una conca; malla per al simulador del navegador | W |
| `prepara_zones.py`, `creua_zones.py`, `punts_model.py` | Zones ACA, creuament amb OSM i punts del model | W, L |

### Simulació 2D i validació
| Script | Què fa | Estat |
|---|---|---|
| `simula_2d.py` | Pluja sobre el relleu (esquema inercial, Bates 2010). Opcions desactivades per defecte | W |
| `valida_sim2d.py` | Simulació vs carrers citats a la premsa | L |
| `bombers.py`, `premsa.py`, `mar.py` | Actuacions de Bombers (dades obertes), premsa i estat de la mar | W, L |
| `llindars_riu.py`, `index_episodis.py` | Llindars de riu i índex d'episodis per a la web | L, W |

### Pilot inicial (no els crida cap workflow)
`retalla_mde.py`, `delimita_conca.py`, `dibuixa_conca.py`: delimitació original de la Ridaura. Per a conques noves es fa
servir `mdt_cat.py` i el workflow `conca_nova.yml`.

## Convencions

- **Temps en UTC**, pas de **5 min** (`DT`) a tot el que és cabal; la pluja en **mm per pas** (no mm/h) dins dels models.
- Les marques de temps de pluja són el **final** de l'interval (hora que acaba a t).
- **Opcions noves, desactivades per defecte**: amb els valors per defecte, el resultat ha de ser idèntic a l'anterior
  (`tests/test_simula_2d.py::test_resultat_de_referencia` ho vigila per al nucli de la sim 2D).
- Els scripts s'importen entre ells amb `from sb import ...` (scripts/ és al `sys.path`): no són un paquet.
- Res de dades privades (intervencions) ni noms de projectes interns al repo: `tests/test_scripts.py` ho comprova.
- Fitxers grans (MDT, cobertes, edificis...) a GitHub Releases, no al repo; la web només baixa resultats.

## Tests

```
pip install -r requirements-tests.txt
python3 -m pytest              # ~25 s; sense xarxa
python3 -m pytest tests/test_previsio.py -k pic   # un sol test
```

| Fitxer | Què comprova |
|---|---|
| `test_model_cabal.py` | Balanç de volum, llindar, phi, i que el model desat reprodueix el seu NSE (0,873) i pic (206 m³/s) del 4/10 |
| `test_episodi.py` | Període de retorn als cabals de referència i extrems, mètode racional (unitats), retard |
| `test_radar.py` | Z-R (Marshall-Palmer i dues branques), durades, lectura d'un compost ODIM sintètic, factors de correcció |
| `test_humitat.py` | Dipòsit d'humitat i Ia calibrada del 4/10 (≈153 mm) |
| `test_pluja_prevista.py` | Moviment per correlació de fase, combinació nowcast/AROME i què passa si falla una font |
| `test_previsio.py` | Previsió completa amb un Supabase fals i les dades reals: dia sec nivell 0, pic del 4/10 T100, files i avís desats |
| `test_simula_2d.py` | Llac en repòs, conservació de massa amb pluja, flux pendent avall, resultat de referència, classes de perill |
| `test_sb.py` | Paginació i capçaleres de Supabase |
| `test_scripts.py` | Tots els scripts compilen i tenen descripció; els workflows criden scripts que existeixen; res privat |

`tests/conftest.py` té `supabase_fals`: una base de dades en memòria amb la mateixa interfície que `sb.py`. Per provar un
script que llegeix de Supabase, omple `supabase_fals.taules["<taula>"]` amb files i crida la funció.

**Afegir un test**: un fitxer `tests/test_<tema>.py` amb funcions `test_...`. El CI (`.github/workflows/tests.yml`)
l'executa a cada PR que toqui `scripts/`, `tests/` o `config/`.

## Com afegir...

- **Una conca nova**: `config/<conca>.json` (copiar `cabrera.json`), workflow `conca_nova.yml`; vegeu `docs/replicar.md`.
- **Una opció a la sim 2D**: argument nou a `simula_2d.py` desactivat per defecte, la lògica en un mòdul a part
  (com `passos_2d.py` o `diposit.py`) i un test que comprovi que sense l'opció el resultat no canvia.
- **Un pas nou al directe**: un script que es pugui cridar sol, afegit a `vigila.yml` amb `timeout` i `|| echo`
  (si falla, la resta continua), i un test amb `supabase_fals`.

## Reordenació proposada (fase 2)

Quan les PR obertes estiguin fusionades, moure `scripts/` a carpetes per tema sense canviar cap càlcul:

```
scripts/
  comu/      sb.py, pluvios_propers.py, aca_arxiu.py
  directe/   aca_aforador.py, radar_conca.py, radar_corregit.py, previsio.py, pluja_prevista.py, model_cabal.py, humitat*.py, episodi.py
  pluja/     pluja_catalunya.py, pluviometres_cat.py, correccio_*.py, radar_graella.py, pluja_xema.py, xema_maxims.py, calibra_zr.py
  terreny/   mdt_cat.py, met2_cat.py, cobertes.py, sols.py, cadastre*.py, planta_baixa.py, passos_cat.py, obres_cat.py, ...
  sim2d/     simula_2d.py, passos_2d.py, diposit.py, clavegueram_cat.py, valida_sim2d.py
  validacio/ bombers.py, premsa.py, mar.py, llindars_riu.py, valida_pluja_prevista.py
  pilot/     retalla_mde.py, delimita_conca.py, dibuixa_conca.py
```

Cal actualitzar a la vegada les rutes de tots els workflows, els `sys.path` dels imports i aquesta guia; els tests
(`test_cada_workflow_crida_scripts_que_existeixen`) detecten qualsevol ruta trencada.

## Branques: `main` i `proves`

- **`main`**: el que funciona en directe. `vigila.yml` (previsió cada 10 min) es llança amb `--ref main` i les
  programacions de GitHub només corren a la branca per defecte; GitHub Pages es publica des de `main`.
- **`proves`**: branca permanent per anar provant. Les PR noves s'obren contra `proves`; els tests (CI) hi corren a cada
  PR i a cada push. Els workflows a mà es poden llançar sobre `proves` (Actions → Run workflow → branca `proves`), però
  els que fan commits de dades els desen a la branca on corren.
- **Passar a main**: quan una cosa està provada, una PR `proves` → `main`. Per tenir `proves` al dia, una PR o un merge
  `main` → `proves` de tant en tant.
- **Web de proves**: a cada push a `proves`, `web_proves.yml` (scripts/web_proves.py) publica les pàgines d'aquesta
  branca a https://correvents.github.io/inundacions/proves/ amb una franja taronja. Fa servir les dades de la web
  principal, excepte els fitxers de `data/`/`config/` que la branca canvia. Només escriu a la carpeta `proves/` de main.
