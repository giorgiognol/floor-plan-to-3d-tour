[English](README.md) · **Italiano**

<p align="center"><img src="docs/images/tour.it.webp" width="100%" alt="Video: la pianta di uno studio dentistico diventa una visita 3D, con sala d'attesa, corridoio e sala operativa."></p>

# Dalla planimetria alla visita 3D

**Trasforma una planimetria in stanze 3D arredate, da visitare camminando nel browser.**

Scrivi le misure in un file. Blender costruisce le stanze e calcola la luce. Alla fine hai una cartella che funziona su qualsiasi sito, anche dal telefono.

**[Entra in un esempio vero](https://giorgiognoli.com/dental-clinic-3d-tour/)**: uno studio dentistico di 13 ambienti, costruito dalla sua planimetria. Le scritte sono in inglese. C'è anche il [video completo](https://youtu.be/LQ9DUL8bzHM), un minuto in inglese.

**Guida passo passo: [italiano](docs/guide.it.md) · [inglese](docs/guide.en.md)**

> **Preferisci che lo installi io?** Il codice è gratuito. Posso installarlo sul tuo computer e costruire con te la prima visita, dalla tua planimetria. Questa parte è a pagamento. [Scrivimi su LinkedIn](https://www.linkedin.com/in/giorgiognoli).

## A chi serve

- **Architetti e ingegneri:** il cliente cammina nel progetto prima che inizino i lavori.
- **Interior designer:** cambi il colore di una parete o sposti un divano, poi ricostruisci.
- **Imprese edili:** mostri l'appartamento finito quando il cantiere è ancora aperto.
- **Agenzie immobiliari:** fai vedere un appartamento vuoto con i mobili dentro.

## Provalo in cinque minuti

Per questa parte servono Python 3.9 o successivo e Node 20 o successivo. Blender serve dopo.

```bash
git clone https://github.com/giorgiognol/floor-plan-to-3d-tour.git
cd floor-plan-to-3d-tour
npm install
python3 scripts/plan.py
python3 -m http.server 8000 -d web
```

Apri http://localhost:8000. Cammini in un appartamento a scatole grigie, con le misure giuste:

<p align="center"><img src="docs/images/preview.jpg" width="49%" alt="Anteprima con i mobili come scatole semplici."> <img src="docs/images/plan.jpg" width="49%" alt="La pianta dentro la visita. Un clic su una stanza ti porta lì."></p>

## Costruisci la visita vera

Installa [Blender 5.3](https://www.blender.org/download/), poi:

```bash
pip install -r requirements.txt
./build.sh 16 512    # prova veloce, luce grezza
./build.sh           # qualità finale
```

La prima volta lo script scarica i materiali da Poly Haven. Su Windows lancialo da Git Bash o da WSL.

Questo è l'appartamento di esempio nel browser, così come esce da `./build.sh`. Il calcolo della luce ha richiesto circa 4 minuti su una scheda NVIDIA A10:

<p align="center"><img src="docs/images/flat-living.jpg" width="49%" alt="Soggiorno dell'appartamento di esempio, con il sole sul tappeto."> <img src="docs/images/flat-bedroom.jpg" width="49%" alt="Camera dell'appartamento di esempio."></p>
<p align="center"><img src="docs/images/flat-kitchen.jpg" width="49%" alt="Cucina dell'appartamento di esempio."> <img src="docs/images/flat-bathroom.jpg" width="49%" alt="Bagno dell'appartamento di esempio."></p>

## Usa la tua planimetria

È tutto in [`plan.json`](plan.json): muri, porte, finestre, stanze, mobili e viste, in metri. `python3 scripts/plan.py` lo controlla e ti dice cosa correggere, anche se in una stanza non si riesce a entrare. I messaggi sono in inglese:

```
plan.json needs a fix:
- furniture 1 (rug) at [1.0, 1.9] goes 35 cm outside 'living'
```

La [guida](docs/guide.it.md) spiega ogni campo.

## Lo studio dentistico

<p align="center"><img src="docs/images/clinic-treatment-room.jpg" width="32%" alt="Sala operativa."> <img src="docs/images/clinic-sterilisation.jpg" width="32%" alt="Sala di sterilizzazione."> <img src="docs/images/clinic-corridor.jpg" width="32%" alt="Corridoio."></p>

I muri seguono la planimetria vera. L'arredo è una proposta. Riuniti e macchinari li ho modellati per quel progetto, quindi qui non ci sono.

## Limiti

- Le misure le leggi tu dal disegno. Il codice non legge da solo un'immagine o un PDF.
- I muri sono dritti e seguono due direzioni. Niente muri obliqui, un piano alla volta.
- I mobili sono generici. Non sono il modello esatto di un negozio.
- La luce finale richiede una buona scheda grafica. Su un portatile normale può volerci qualche ora.

## Licenza

Codice: [MIT](LICENSE), gratuito anche per uso commerciale. Materiali e modelli: [Poly Haven](https://polyhaven.com), CC0. Visore: [three.js](https://threejs.org), MIT.

Fatto da [Giorgio Gnoli](https://github.com/giorgiognol). Crediti: l'idea è partita da una guida di [Kevin Vaghasiya](https://x.com/KevinVaghasiya5).
