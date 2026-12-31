# Soundlab

Soundlab is a command-line tool for generating sound effects and loops as WAV files and analyzing 16-bit PCM WAVs. It runs locally without samples, online services, or a game engine.

## Quick start

With Python 3.10 or later, run these commands from the project directory.

```sh
python -m pip install -r requirements.txt
python soundlab.py list
python soundlab.py generate --preset coin --out audio
python soundlab.py inspect audio/coin.wav
```

## Customize sounds

Generate four variations of a hit, pitched down three semitones.

```sh
python soundlab.py generate --preset hit --pitch -3 --variations 4 --seed 7 --out audio
```

To design your own sound, save the `spec` object from `python soundlab.py show hit` as `sound.json`. Run `python soundlab.py schema` to see the available parameters.

```sh
python soundlab.py generate --spec sound.json --name click --out audio
```

The same input and seed reproduce the same sound. Regenerating a group removes obsolete Soundlab variations. Overwriting unrelated files requires `--force`.

## Automation

Run `python soundlab.py batch sounds.json --out audio` with a JSON array of jobs, such as `[{"preset":"coin"},{"preset":"hit"}]`. You can also reuse the `recipe` returned by `inspect` as a job. Use `-` as the JSON filename to read from stdin.

Commands return JSON with `"ok": true` and exit code 0 on success, or `"ok": false`, an error message, and exit code 1 on failure.

For optional Godot C# export, see `python soundlab.py csharp --help`.

## Tests

Run `python -m unittest` locally or `python benchmark.py` to measure performance. GitHub Actions runs the tests on Python 3.10 and 3.12 for branch pushes and pull requests targeting `main`.
