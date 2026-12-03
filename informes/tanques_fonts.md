# Quina font detecta millor les tanques i murs? Prova a Olot

**3/12/2026.** La PR #43 posa les tanques de parcel·la com a barreres a la sim 2D, estimades amb el Cadastre. Aquí es
comparen cinc fonts per saber quina troba millor els murs i tanques reals, que desvien l'aigua cap al carrer (excepte
per les portes): el Cadastre, la Referència Topogràfica Local de l'ICGC, el LiDAR de l'ICGC, Mapillary i l'ortofoto.
Google Street View no es fa servir perquè les condicions d'ús no ho permeten.

## Resum

- **La millor font és la Referència Topogràfica Local (RTL) de l'ICGC**, on n'hi ha. És la cartografia 1:1.000 dels
  nuclis urbans i té cada tancament dibuixat a mà, amb el tipus: mur (d'almenys 40 cm d'alt), tàpia (mur prim),
  filat, tanca, tanca de vegetació i mur de contenció. Cobreix 333 municipis, que són un 32 % de la longitud de tanques
  de Catalunya. Hi són Castell-Platja d'Aro (2024), Lloret, Tossa i Blanes (2024), Mataró (2022), Tarragona (2021) i
  Olot (2020). Granollers i Cabrera de Mar no hi són. No té l'alçada, i a Olot tampoc no té les portes.
- **A la resta de Catalunya, el Cadastre (#43) funciona prou bé.** A Olot, el 83 % de les seves línies són un tancament
  real (±1 m) i troba el 65 % dels murs. No en sap el tipus: un 15 % de la seva longitud són bardisses o filats. No té
  els murs de dins de la parcel·la.
- **El LiDAR no serveix sol, però és un bon complement.** Sol, troba només un terç dels murs i confon cotxes i terrats
  amb murs. Sobre una línia que ja tenim, en dona l'alçada: la mediana dels murs és d'1,5 m, i un 22 % fan menys d'1 m.
  La sim ara hi posa 1 m a tot arreu. El tipus (mur, filat o bardissa) no el distingeix bé.
- **Mapillary no serveix com a font general.** A Olot només hi ha imatges de les avingudes i les carreteres, i els murs
  i tanques només surten com a detecció dins de cada foto, sense coordenades. Podria servir per comprovar portes o
  sòcols en llocs concrets. No l'he pogut provar amb dades perquè cal un token.
- **L'ortofoto (25 cm, 2025) només serveix per revisar a ull.** No veu sota els arbres ni l'alçada, i fer-la servir de
  manera automàtica demanaria entrenar un model.

**Combinació recomanada:** tanques de la RTL on n'hi hagi i del Cadastre a la resta, l'alçada de cada tram amb el
LiDAR (1 m on no n'hi hagi dades) i les portes dels portals del Cadastre.

## Zona de prova i fonts

- **Zona**: Olot, 7 fulls d'1 km² (x 456-459 km, y 4.668-4.671 km, ETRS89 UTM 31N). Només es compta dins de les illes
  urbanes de la RTL, amb 3 m de marge: 270 ha. Hi ha cases aïllades amb jardí (Malagrida), cases en filera amb patis,
  blocs, i el centre.
- **Cadastre**: `tanques_17121.json.gz` de la Release `tanques-cat` (PR #43). Són 111 km de línia a la zona.
- **RTL**: `topografia-local-v1r0-olot-2020` (Geopackage 2D, ICGC, CC BY 4.0), capa `_300_construccions_l`. A la zona hi
  ha 184 km de tancaments: 105 km de mur, 26 km de tàpia, 12,5 km de filat, 38 km de tanca de vegetació i 3 km de tanca.
  També hi ha 21,5 km de mur de contenció. És la referència per comparar les altres fonts.
- **LiDAR Territorial 2021-2023** (ICGC, fulls LAZ d'1 km): 17 punts/m², però només uns 2 punts per metre de mur, perquè
  es veu des de dalt. L'ICGC classifica els murs com a vegetació baixa o mitjana, per l'alçada. Es separen per l'NDVI
  dels punts (vermell i infraroig de l'ortofoto simultània).
- **Ortofoto** `ortofoto_25cm_color_2025` (WMS de l'ICGC) per als mapes i per revisar 48 mostres a ull.
- **Mapillary**: cobertura mirada al web; documentació de l'API v4.

## Resultats

### Cadastre (#43) comparat amb la RTL

| | ±1 m | ±2 m |
|---|---|---|
| murs i tàpies de la RTL que troba | 65 % | 73 % |
| tanques de vegetació que troba | 75 % | 80 % |
| filats que troba | 38 % | 44 % |
| murs de contenció que troba | 46 % | 55 % |
| línies del Cadastre que són un tancament de la RTL | 83 % | 88 % |
| línies del Cadastre que són un mur o una tàpia | 71 % | 76 % |

- La posició és bona: quan coincideix, la distància mediana a la línia de la RTL és de 0,17 m (p90 0,63 m).
- Les línies del Cadastre són un 62 % mur o tàpia, un 8 % mur de contenció, un 10 % bardissa, un 5 % filat o reixa i un
  14 % no tenen cap tancament a la RTL.
- **Què li falta.** El 28 % de la longitud de murs de la RTL no té cap línia del Cadastre a menys de 2 m. En una mostra de
  12 a l'ortofoto, n'hi ha 5 de murs de dins de la parcel·la (jardí, terrassa, piscina), 3 de divisions de patis en
  cases en filera, 2 de murs sota els arbres i 2 d'altres.
- **Què sobra.** En una mostra de 24 línies del Cadastre sense tancament a la RTL, 6 són murs reals (desplaçats més
  d'1,5 m o que la RTL no té). 14 no tenen res: aparcaments, camps d'esport, espais oberts o l'interior d'edificis. Les
  altres 4 són dubtoses.

### LiDAR 2021-2023

- **Sol** (cel·les de 0,25 m amb punts a 0,4-3 m, línies allargades i primes): troba el 36 % dels murs i tàpies de la
  RTL (±1 m), o el 46 % a ±2 m. Dels murs que detecta, el 57 % són un tancament de la RTL (±1 m), o el 70 % a ±2 m. En
  una mostra de 12 deteccions sense tancament a la RTL, 3 són cotxes aparcats, 2 són terrats i 3 són objectes o
  vegetació. Només unes 4 semblen murs reals.
- **Alçada sobre línies conegudes** (percentil 90 dels punts no vegetals a 0,3 m de la línia):

| tipus RTL | mediana | p25-p75 | < 1 m | trams amb dades |
|---|---|---|---|---|
| mur | 1,49 m | 1,05-2,00 m | 22 % | 79 % |
| tàpia | 1,61 m | 1,19-2,06 m | 16 % | 76 % |
| mur de contenció | 1,76 m | 1,25-2,30 m | 14 % | 81 % |

  L'alçada inclou la reixa o el filat que hi pugui haver a sobre del mur. Per a la sim, la part que fa de barrera és el
  sòcol d'obra, que pot ser més baix.
- **Tipus.** Amb un arbre de decisió validat per blocs de 500 m, el LiDAR encerta el tipus (mur, filat o bardissa) en
  el 52 % de la longitud. Si només ha de dir si és un mur o no, encerta el 64 %. Quan diu «mur» té raó el 85 % de les
  vegades, però només troba el 59 % dels murs. Els murs baixos amb reixa a sobre li semblen filats, i els murs amb heura
  o sota arbres li semblen bardisses.
- **Línies del Cadastre sense res dret.** El LiDAR marca com a «res» el 59 % de les línies del Cadastre que no tenen cap
  tancament a la RTL. Però també hi marca l'11 % de les que són murs reals: probablement murs de menys de 0,4 m, murs
  sota arbres o trams on la línia del Cadastre queda a més de 0,3 m del mur. Per això només aporta una mica.

### Mapillary

- **Cobertura a Olot** (web, 3/12/2026): hi ha imatges de les avingudes, les rondes i les carreteres. La majoria de
  carrers de cases (bona part de Malagrida i dels barris del sud i de l'est) no en tenen.
- **Dades**: l'API v4 dona, per cada foto, la segmentació `construction--barrier--wall` i
  `construction--barrier--fence`. Són polígons dins de la imatge, no línies amb coordenades. Per fer-ne tanques caldria
  projectar cada detecció des de la càmera. No hi ha cap classe per a portes ni portals. Límits: 10.000 cerques per
  minut i caixes de menys de 0,01 graus quadrats.
- **Què aporta**: és l'única font que veu de prop si un mur té reixa a sobre, quina alçada fa el sòcol i on són les
  portes. No serveix per cobrir tot Catalunya. No s'ha provat amb dades: falta un token gratuït de mapillary.com.

### Ortofoto 25 cm

Serveix per revisar a ull. Totes les mostres d'aquest informe s'han revisat amb l'ortofoto de 2025. No veu els murs
sota els arbres, no en dona l'alçada i no distingeix una bardissa amb sòcol d'una sense. La RTL ja és, de fet,
l'ortofoto interpretada a mà per l'ICGC.

## Comparació

| | Cadastre (#43) | RTL ICGC | LiDAR 2021-23 | Mapillary | Ortofoto 25 cm |
|---|---|---|---|---|---|
| cobertura | tot Catalunya | 333 municipis (32 % de les tanques) | tot Catalunya | avingudes i carreteres | tot Catalunya |
| posició | bona (83 % encerta, ±1 m) | referència (precisió 1:1.000) | sol, només 1/3 dels murs | sense coordenades | a ull |
| opac, reixa o vegetació | no | sí | poc fiable | sí (mur o tanca) | a ull |
| alçada | no | no (2D) | sí | estimable | no |
| portes | sí (portals) | no (a Olot) | no | a la foto | a vegades |
| data | actual | 2015-2025 segons el municipi | 2021-2023 | variable | 2025 |
| cost per a tot Catalunya | fet (15 s per municipi) | 2,5 GB, minuts | ~6.500 fulls urbans, 2-3 TB, ~70 h en un Mac | projectar milers de fotos | caldria un model d'IA |

## Recomanació

1. **Geometria i tipus.** Fer servir la RTL on n'hi hagi i el Cadastre a la resta. A la sim:
   - mur, tàpia i mur amb tanca o filat són una barrera opaca;
   - el mur de contenció és un esglaó (sovint ja surt al MET d'1 m);
   - el filat i la tanca deixen passar l'aigua i no són barrera;
   - la tanca de vegetació és porosa i convé provar-la amb i sense barrera, perquè no se sap si té sòcol.
2. **Alçada.** Calcular-la amb el LiDAR per a cada tram de 5 m, en lloc de posar 1 m a tot arreu, i deixar 1 m on no
   n'hi hagi dades. Es pot fer per conques, quan calgui, o per a tot Catalunya en unes quantes nits.
3. **Portes.** Fer servir els portals del Cadastre (#43), també on es facin servir les tanques de la RTL.
4. **Mapillary i ortofoto.** Fer-los servir només per revisar punts concrets.

## Mapes

A `/mnt/project-files/tanques/fonts_olot/`:
- `olot_malagrida.png`, `olot_sud.png` i `olot_est.png`. Cada mapa té tres panells: (1) la RTL, (2) el Cadastre amb
  les portes i (3) el Cadastre classificat amb el LiDAR, amb el gruix segons l'alçada.
- `mostra_cadastre_sense_rtl.png` (24 línies del Cadastre sense tancament a la RTL) i `mostra_rtl_sense_cadastre_i_lidar.png`
  (12 murs de la RTL que el Cadastre no té i 12 deteccions del LiDAR sense tancament a la RTL).

## Com s'ha fet

`scripts/tanques_fonts.py`:
- `redueix full.laz sortida/`: d'un full LiDAR (300-500 MB) en treu un npz de 40-50 MB, en 40 s en un Mac. Té l'MDT de
  0,5 m, els punts que no són terreny a 0,2-4 m d'alçada (amb l'NDVI) i els recomptes de punts que toquen terra.
- `compara --rtl ... --cadastre ... --lidar sortida/*.npz`: calcula tots els números d'aquest informe.
- `mapa ... --caixa x0 y0 mida`: fa els mapes de tres panells.

Els fulls LiDAR de l'ICGC són a
`datacloud.icgc.cat/datacloud/lidar-territorial/laz_unzip/full10kmXXYY/lidar-territorial-v3r1-full1kmXXXYYYY-2021-2023.laz`.
La RTL de cada municipi és a `datacloud.icgc.cat/datacloud/topografia-local/gpkg2d/`. Des del contenidor del núvol no
s'hi arriba: s'han baixat des del Mac.
