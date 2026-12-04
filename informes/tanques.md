# Tanques i murs de parcel·la a la simulació 2D

**2/12/2026.** Sense tanques, a la sim 2D l'aigua travessa jardins i patis com si fossin carrer. Aquí s'estimen les
tanques amb el Cadastre i es posen com a barreres. És una opció i, per defecte, està desactivada.

## Com s'estimen (scripts/tanques.py, Release `tanques-cat`)
- El **límit de cada parcel·la urbana edificada** (INSPIRE CadastralParcels) es considera una tanca. Si toca una altra
  parcel·la és una *mitgera*; si toca l'espai públic és una *façana*.
- Es treuen els trams on hi ha un edifici (la paret ja fa d'obstacle) i els límits dels solars sense edificar.
- **Portes**: hi ha una obertura de 4 m a cada portal del Cadastre (INSPIRE Addresses) que és a menys de 6 m de la
  façana. Si una parcel·la no en té cap, se li posa una porta al mig del tram de façana més llarg.
- **Rieres**: on una riera amb conca de 0,5 km² o més travessa una tanca, s'hi deixa un pas de 6 m, perquè la tanca
  no faci de presa.
- **Tot Catalunya**: 947 municipis, 50.800 km de tanca i 793.000 portes. Cada municipi tarda uns 15 s a GitHub Actions.

## Validació amb OpenStreetMap (Platja d'Aro, 2 m de tolerància)
| barrera OSM | km a OSM | % que coincideix amb l'estimació |
|---|---|---|
| mur (wall) | 4,7 | 48 % |
| tanca (fence) | 5,6 | 24 % |
| bardissa (hedge) | 2,0 | 72 % |
| mur de contenció | 0,8 | 63 % |

OSM només té uns 13 km de barreres mapades i nosaltres n'estimem 400 km a la mateixa caixa. Moltes de les tanques d'OSM
que no coincideixen no són de parcel·la: les de camps d'esport, carreteres o el golf. Per validar-ho bé caldria el
núvol de punts LiDAR de l'ICGC, que només es pot baixar des del Mac.

## A la simulació (scripts/tanques_2d.py, `simula_2d.py --tanques`)
Per saber quina part de cada cara de la reixa tanca una tanca, es tracen línies de mostreig cada 0,5 m entre els
centres de les dues cel·les. A la part tancada, l'aigua només hi passa quan supera la cresta, que és el terra més
`--tanques-alcada` (1 m per defecte). Per la part oberta, que són les portes i els forats, l'aigua hi passa com sempre.
`--tanques-tipus façana|mitgera` serveix per provar cada tipus per separat.

## Prova: episodi del 3-4/10/2026, nucli de Platja d'Aro
El domini és de 4,2 × 3,9 km, amb cel·les de 5 m, el MET d'1 m de 2021-23, edificis i un llindar d'absorció de 120 mm.
**Només hi entra la pluja local**: el cabal que arriba de més amunt per la Ridaura no hi entra, perquè el domini no
inclou tota la conca. Per tant, la prova mira el recorregut de l'escorrentia urbana, no el desbordament del riu.

| | sense tanques | amb tanques |
|---|---|---|
| superfície amb >15 cm (tot el domini) | 150 ha | 161 ha (+7 %) |
| dins de parcel·les tancades, >15 cm | 18,3 ha | 23,0 ha |
| fora de les parcel·les (carrers i espais oberts), >15 cm | 131,9 ha | 138,4 ha |
| carrers on el calat puja ≥10 cm | | 16,8 ha (baixa ≥10 cm en 2,3 ha) |
| zones residencials (cobertes 23, 25), >15 cm | 26,9 ha | 31,8 ha |
| soterranis amb ≥15 cm a tocar | 403 | 440 |
| temps de càlcul | 64 min | 76 min |

Lectura:
- Amb tanques, l'escorrentia ja no s'escampa en làmina per dins de les parcel·les i **es concentra als carrers**. Els
  carrers fan més de canal i hi ha 16,8 ha de carrer amb 10 cm o més de calat afegit.
- Dins de les parcel·les també hi ha més aigua, perquè hi queda la pluja que hi cau i la que no pot sortir cap avall.
  Probablement això ho exagera. Les tanques reals tenen forats de desguàs, reixes i portes que no tanquen a ras de
  terra, i el sòcol no sempre fa 1 m. La sim tampoc no té en compte que els jardins infiltren més que el carrer.
- Hi ha 37 soterranis més amb aigua a tocar (+9 %), perquè l'aigua arriba concentrada a les façanes que donen al carrer.

Mapa de diferències: `/mnt/project-files/tanques/diferencia_4oct_platja_aro.png`.

## Sensibilitat
Aquí «fora de les parcel·les» vol dir fora dels recintes que tanquen les tanques, comptant també els forats de les
portes. Per això els números no coincideixen exactament amb els de la taula de dalt.

| variant | >15 cm dins parcel·les | >15 cm fora | carrers que pugen ≥10 cm | carrers que baixen ≥10 cm | soterranis |
|---|---|---|---|---|---|
| sense tanques | 18,3 ha | 131,9 ha | | | 403 |
| totes, 1 m | 23,0 ha | 138,4 ha | 10,5 ha | 1,4 ha | 440 |
| totes, 0,3 m | 21,8 ha | 137,9 ha | 4,7 ha | 1,1 ha | 437 |
| només façanes, 1 m | 20,6 ha | 137,8 ha | 10,6 ha | 1,1 ha | 405 |

L'efecte als carrers ve sobretot de les tanques de façana. Les mitgeres afegeixen sobretot aigua dins les parcel·les i
als soterranis. Amb un sòcol de 0,3 m, l'efecte als carrers es queda en menys de la meitat.

## Següents passos
1. Fer-ho amb tota la conca de la Ridaura, perquè hi entri el riu, i comparar-ho amb les intervencions i la premsa
   del 4/10 (quins carrers s'hi van inundar).
2. Validar les tanques amb el LiDAR de l'ICGC, des del Mac.
