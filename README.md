# soundlab

Erzeugt Spielsounds für Godot mit C#. Das Tool hat keine Oberfläche: Eine KI ruft es auf der Kommandozeile auf, jeder Befehl antwortet mit genau einem JSON-Objekt.
Alle Klänge werden berechnet. Es gibt keine Samples, keine Downloads und keinen Online-Dienst.

Voraussetzung: Python 3.10 oder neuer und `pip install numpy`.

## Anleitung für die KI

1. `python soundlab.py list` zeigt alle Presets mit Beschreibung.
2. Passendes Preset direkt in den Godot-Projektordner erzeugen (`generate`, mehrere auf einmal mit `batch`).
3. Mit `inspect` das Ergebnis messen, weil du es nicht hören kannst: Dauer, Lautstärke, Tonhöhe, Frequenzverteilung, Hüllkurve.
4. Passt kein Preset: `show <preset>` als Vorlage nehmen, mit `schema` alle Parameter nachlesen, eigene Spec schreiben.
5. Zum Schluss `csharp` aufrufen, das schreibt die C#-Klasse zum Abspielen. Nach neuen oder umbenannten Sounds wiederholen.

Erfolg: `"ok": true` und Exitcode 0. Fehler: `"ok": false`, Exitcode 1, `error` nennt die Ursache.

```
python soundlab.py generate --preset coin --out C:/spiel/audio
python soundlab.py generate --preset footstep_grass --variations 5 --out C:/spiel/audio
python soundlab.py generate --preset explosion --name bomb --pitch -5 --length 1.5 --seed 3 --set reverb.mix=0.5 --out C:/spiel/audio
python soundlab.py generate --spec my_sound.json --name my_sound --out C:/spiel/audio
python soundlab.py batch sounds.json --out C:/spiel/audio
python soundlab.py inspect C:/spiel/audio/coin.wav
python soundlab.py csharp --sounds C:/spiel/audio --out C:/spiel/scripts/Sfx.cs --namespace MeinSpiel
```

`-` statt eines JSON-Dateinamens liest von stdin.

### Batch-Datei

```json
{"sounds": [
  {"preset": "jump", "name": "player/jump"},
  {"preset": "hit", "name": "enemy/hit", "variations": 4, "pitch": -3},
  {"name": "beam", "spec": {"layers": [
    {"wave": "saw", "freq": [900, 200], "duration": 0.4, "lowpass": [6000, 800]},
    {"wave": "noise", "duration": 0.1, "highpass": 3000, "gain": 0.5}
  ], "reverb": {"time": 0.5, "mix": 0.15}}}
]}
```

### Gut zu wissen

- Gleiche Eingabe und gleicher `seed` ergeben dieselbe Datei.
- Jede Datei enthält ihr Rezept. `inspect` gibt es als `recipe` aus, und so lässt es sich mit `batch` wieder erzeugen oder ändern.
- Eigene Dateien werden überschrieben, fremde nur mit `--force`.
- `variations` legt `name_01.wav`, `name_02.wav` usw. an. In C# ist das ein einziger Sound, der bei jedem Abspielen zufällig wählt.
- Mit `"loop": Sekunden` entsteht ein nahtloser Loop. Ebenen ohne `duration` laufen durch, Ebenen mit `duration` sind Ereignisse darin.
- Die Loop-Punkte stehen in der WAV-Datei. In Godot muss der Import dafür auf „Detect From WAV“ stehen.
- Für `PlayAt` Mono lassen (Standard). Stereo ist nur für Sounds ohne Position sinnvoll.
- Eigene Presets einfach in `presets.json` ergänzen.

## In Godot

Die erzeugte `Sfx.cs` braucht kein Autoload und keine Szene:

```csharp
Sfx.Coin.Play(this);                                  // UI, Musik, ohne Position
Sfx.Explosion.PlayAt(this, GlobalPosition);           // 2D oder 3D
Sfx.FootstepGrass.PlayAt(this, GlobalPosition, volumeDb: -6f, bus: "SFX");

var wind = Sfx.WindLoop.Play(this, volumeDb: -10f);   // Loop, endet mit dieser Node
wind.QueueFree();                                     // oder von Hand
```

Einzelsounds spielen weiter, wenn die aufrufende Node gelöscht wird, zum Beispiel eine eingesammelte Münze.
`PlayAt` bleibt an der Startposition. Soll ein Loop mitwandern, beim zurückgegebenen Player `TopLevel = false` und `Position` auf null setzen.

## Tests

```
python -m unittest
```

## Architektur und Dateiverhalten

Der Einstieg über `python soundlab.py` bleibt gleich. Die Implementierung liegt in `core/`.

- `cli.py` liest die Argumente und liefert JSON. `schema.py` validiert die Eingabe und erzeugt die Datenmodelle aus `models.py`.
- `jobs.py` plant die Ausgaben, lädt die Presets pro Batch einmal und wendet die Änderungen aus `transform.py` an.
- `dsp/` berechnet die Audiodaten unabhängig von Dateisystem und Godot. Die Länge einzelner Ereignisse und die Gesamtlänge von Einzelsounds sind nach der Transformation auf 120 Sekunden begrenzt. Bei Loops dürfen Vorlauf, Loop und Überblendung zusammen höchstens 122 Sekunden dauern.
- `wav.py` liest und schreibt Audio und Rezept. `analysis.py` berechnet Messwerte. `godot.py` liest für den Export nur die Metadaten.

Ein Batch rendert zunächst alle Dateien in ein temporäres Verzeichnis. Erst danach ersetzt er die Zieldateien und entfernt überzählige eigene Varianten derselben Gruppe. Bei einem Fehler beim Umbenennen versucht das Tool, die bisherigen Dateien wiederherzustellen. Ein Prozessabbruch oder Stromausfall während dieser Übernahme kann einen unvollständigen Stand hinterlassen.

Neue Rezepte enthalten `schema_version`, `engine_version` und bei Varianten den Index `variation`. Ein einzelnes Variantenrezept lässt sich über `batch` neu erzeugen, ohne die Geschwister zu entfernen. Ältere Rezepte ohne Versionsangaben bleiben lesbar. Ein neuer Auftrag mit `variations` ersetzt die gesamte Gruppe. Bei fremden WAVs und Einzelsounds wie `level_10.wav` bleibt die Zahl Teil des Namens.

## Performance messen

`python benchmark.py --runs 3` misst 100 kurze Sounds, alle Presets, deren Analyse und den C#-Export in einem temporären Projekt. Die Ausgabe zeigt Median, Minimum und Maximum in Sekunden. Ab dem zweiten Durchlauf werden bereits erzeugte Dateien ersetzt.
