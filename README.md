# Soundlab

Soundlab erzeugt Soundeffekte und Loops als WAV-Dateien und analysiert 16-Bit-PCM-WAVs. Das Kommandozeilentool arbeitet lokal und benötigt weder Samples noch eine Game-Engine.

## Schnellstart

Du brauchst Python 3.10 oder neuer. Führe diese Befehle im Projektordner aus.

```sh
python -m pip install -r requirements.txt
python soundlab.py list
python soundlab.py generate --preset coin --out audio
python soundlab.py inspect audio/coin.wav
```

## Sounds anpassen

```sh
python soundlab.py generate --preset hit --pitch -3 --variations 4 --seed 7 --out audio
python soundlab.py show hit
python soundlab.py schema
```

Mit `show` erhältst du die Vorlage eines Presets. Speichere das enthaltene `spec`-Objekt als JSON und passe es mithilfe von `schema` an. Für mehrere Sounds fasst du die Aufträge in einer JSON-Liste zusammen.

```sh
python soundlab.py generate --spec sound.json --name click --out audio
python soundlab.py batch sounds.json --out audio
```

Bei gleicher Eingabe und gleichem Seed ist das Ergebnis reproduzierbar. `inspect` liefert neben Messwerten das eingebettete Rezept, das du in einer Batch-Liste wiederverwenden kannst. Beim erneuten Erzeugen einer Gruppe entfernt Soundlab überzählige eigene Varianten. Fremde Dateien werden nur mit `--force` überschrieben.

## Automatisierung

Bei Erfolg gibt Soundlab JSON mit `"ok": true` aus und beendet sich mit Exitcode 0. Bei Fehlern liefert es `"ok": false`, eine Fehlermeldung und Exitcode 1. Mit `-` als Dateinamen liest Soundlab JSON von der Standardeingabe.

Für Godot gibt es einen optionalen C#-Export. Die Optionen zeigt `python soundlab.py csharp --help`.

## Tests

`python -m unittest` startet die Tests lokal. GitHub Actions führt sie bei jedem Branch-Push und bei Pull Requests nach `main` mit Python 3.10 und 3.12 aus. `python benchmark.py` misst die Laufzeiten.
