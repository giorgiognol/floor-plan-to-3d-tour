# Guida: dalla planimetria al tour

[Read it in English](guide.en.md)

Serve la planimetria di una casa o di uno studio con almeno una misura scritta. Alla fine hai una cartella da mettere sul tuo sito.

**Esempio:** [lo studio dentistico](https://giorgiognoli.com/dental-clinic-3d-tour/), 13 ambienti, fatto così.

![Sala d'attesa dello studio](images/clinic-waiting-room.jpg)

## 1. Installa

- [Python](https://www.python.org/downloads/) 3.9 o successivo
- [Node](https://nodejs.org) 20 o successivo
- [Blender 5.3](https://www.blender.org/download/), solo per la luce finale

```bash
git clone https://github.com/giorgiognol/floor-plan-to-3d-tour.git
cd floor-plan-to-3d-tour
npm install
pip install -r requirements.txt
```

Se il terminale non trova Blender, indicagli dov'è. Su Mac:

```bash
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
```

## 2. Prova l'appartamento di esempio

```bash
python3 scripts/plan.py
python3 -m http.server 8000 -d web
```

Apri http://localhost:8000. Cammini con W A S D oppure con un clic sul pavimento. I mobili sono scatole: questa anteprima serve a controllare le misure.

![Anteprima](images/preview.jpg)

## 3. Prendi le misure

1. Trova una misura scritta sulla pianta, per esempio una parete di 4,60 m.
2. Misura la stessa parete sullo schermo, in pixel.
3. Dividi i metri per i pixel. Quel numero trasforma in metri tutte le altre distanze.
4. Il punto 0, 0 è l'angolo esterno in alto a sinistra. `x` va a destra, `y` va in basso.

Controlla con una seconda misura scritta sulla pianta. Se la differenza supera i 5 cm, ricomincia dal punto 2.

## 4. Scrivi plan.json

Copia l'esempio e cambialo un blocco alla volta. Dopo ogni blocco lancia `python3 scripts/plan.py`. I messaggi sono in inglese e dicono quale pezzo correggere.

### Dimensioni

```json
"size": [8.4, 6.2],
"height": 2.7,
"sun": 250
```

`size` è larghezza e profondità, muri esterni compresi. `sun` è la posizione del sole in gradi da nord: 90 è est, 180 sud, 250 tardo pomeriggio.

### Muri

```json
{"id": "north", "rect": [0, 0, 8.4, 0.2]}
```

`rect` è sempre `[sinistra, alto, destra, basso]`. Questo muro è lungo 8,4 m e spesso 20 cm.

### Porte e finestre

```json
{"id": "bedroom-door", "wall": "bedroom", "type": "door", "from": 5.1, "to": 5.9, "head": 2.1, "hinge": "from", "into": "bedroom"}
```

- `from` e `to` si leggono sugli assi della pianta. Non si misurano dall'inizio del muro.
- `sill` e `head` sono le altezze del bordo basso e del bordo alto. Alle porte `sill` non serve.
- `type` può essere `window` (finestra), `door` (porta), `front` (ingresso, chiuso) o `gap` (passaggio senza porta).
- In una porta, `into` è la stanza verso cui si apre. `hinge` è `from` o `to`, il lato dei cardini.

### Stanze

```json
{"id": "bath", "name": "Bagno", "rect": [6.3, 3.7, 8.2, 6.0], "floor": "terrazzo", "wall": "#e4e6de"}
```

Il rettangolo va da muro a muro, all'interno. `floor` può essere `wood` (legno), `terrazzo` (graniglia) o `tiles` (piastrelle). `wall` è un colore qualsiasi. Una stanza a L si scrive come due stanze vicine senza muro in mezzo.

### Mobili

```json
{"type": "sofa", "room": "living", "at": [4.27, 1.9], "rot": 90, "size": [2.2, 0.95]}
```

- `at` è il centro del mobile.
- `size` è larghezza e profondità.
- `rot` lo gira in senso orario. Con 0 lo schienale è verso l'alto della pianta, con 90 a destra, 180 in basso, 270 a sinistra.
- `z` è l'altezza da terra, per i quadri e gli oggetti sui tavoli.

| Dove | Tipi |
|---|---|
| Soggiorno | `sofa` divano, `coffee_table` tavolino, `side_table` tavolino di lato, `sideboard` madia, `rug` tappeto, `curtain` tenda, `picture` quadro |
| Cucina e pranzo | `kitchen` cucina, `table` tavolo, `chair` sedia, `pendant` lampada sospesa |
| Camera | `bed` letto, `wardrobe` armadio, `table_lamp` lampada da comodino, `mirror` specchio |
| Bagno | `shower` doccia, `toilet` wc, `basin` lavabo, `mirror` specchio |
| Ovunque | `floor_lamp` lampada da terra, `ceiling_light` luce a soffitto, `block` scatola, `model` modello |

`block` è una scatola semplice, per una scrivania, un bancone o un pilastro. `model` è un modello 3D gratuito di [Poly Haven](https://polyhaven.com/models): scrivi il suo nome in `model`. Alcuni modelli guardano dalla parte sbagliata: `"turn": 180` li corregge. `"scale": 0.9` li rimpicciolisce.

### Viste

```json
{"name": "Camera", "room": "bedroom", "at": [5.2, 2.6], "yaw": 55}
```

Nel tour le frecce passano da una vista alla successiva. La visita parte dalla prima. `yaw` è la direzione dello sguardo: 0 è l'alto della pianta, 90 la destra. Con `"pitch": -10` lo sguardo scende un po'.

![La pianta dentro il tour](images/plan.jpg)

## 5. Calcola la luce

Prima una prova veloce. Mostra gli errori nei mobili:

```bash
./build.sh 16 512
```

Poi la versione finale:

```bash
./build.sh
```

I due numeri sono i campioni (meno rumore) e i pixel della mappa di luce (ombre più nitide). Un appartamento di dimensioni simili ha richiesto circa 20 minuti su un Mac con chip M6, con 384 campioni e 2048 pixel. L'appartamento di esempio ha richiesto circa 4 minuti su una scheda NVIDIA A10 con le impostazioni normali. Senza scheda grafica ci vuole molto di più.

Se le stanze sono troppo scure o troppo chiare, cambia i numeri in `exposure()` dentro `scripts/pack.py`. Poi rilancia solo `python3 scripts/pack.py`.

## 6. Mettilo online

Carica tutta la cartella `web` sul tuo sito, per esempio in `tuosito.it/tour/`. Sono file semplici: niente database e niente programmi sul server. La pagina deve stare su `https`.

Per inserirlo in un'altra pagina:

```html
<iframe src="/tour/" style="width:100%;height:70vh;border:0" allow="fullscreen" title="Tour 3D"></iframe>
```

Le scritte del visore sono in inglese. Si cambiano in `web/index.html` e in `web/app.js`.

Prima di condividerlo, aprilo su un telefono ed entra in ogni stanza.

## Se qualcosa non va

| Cosa vedi | Cosa fare |
|---|---|
| `No plan yet` nel browser | Lancia `python3 scripts/plan.py` |
| Scatole grigie dopo il calcolo | Manca `web/data/baked.json`: leggi le ultime righe di `./build.sh` |
| `blender: command not found` | Imposta `BLENDER`, vedi il punto 1 |
| `nobody can walk into room` | Manca una porta o un mobile blocca il passaggio. Servono 40 cm liberi |
| `too many pieces for this light map` | Usa più pixel: `./build.sh 256 4096` |
| Pagina bianca o nera sul telefono | Aprila su `https`, poi ricarica |

## Cosa non fa questo codice

Non legge le misure dall'immagine. Puoi chiedere a un assistente AI di scrivere un primo `plan.json` dalla foto della pianta. Poi lo controlli con `plan.py` e con l'anteprima.

Lo studio ha anche mobili che qui non trovi: riuniti, sterilizzatrici, pareti in vetro. Sono stati disegnati per quel progetto.

**Preferisci che lo faccia con te?** Installo tutto e costruiamo insieme il primo tour, dalla tua planimetria. Questa parte è a pagamento. [Scrivimi su LinkedIn](https://www.linkedin.com/in/giorgiognoli).
