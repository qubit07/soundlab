import argparse
import json
import sys
from pathlib import Path

from .models import SoundError
from .presets import presets, get_preset
from .schema import schema


def load_json(source):
    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise SoundError(f"Cannot read {source}: {e.strerror}") from None
    try:
        return json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        raise SoundError(f"{source} is not valid JSON: {e}") from None


def parse_set(items):
    out = {}
    for item in items or []:
        path, eq, value = item.partition("=")
        if not eq or not path:
            raise SoundError(f"--set {item!r}: expected path=value, e.g. layers.0.freq=300")
        try:
            out[path] = json.loads(value)
        except json.JSONDecodeError:
            out[path] = value  # plain text, e.g. a note or wave name
    return out


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise SoundError(f"{message}. {' '.join(self.format_usage().split())}")


def build_parser():
    p = Parser(prog="soundlab", description="Procedural game sounds for Godot", formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="all presets")
    sub.add_parser("schema", help="all parameters for your own sounds")
    s = sub.add_parser("show", help="the spec of a preset, as a starting point")
    s.add_argument("preset")
    s = sub.add_parser("generate", help="make one sound, or variations of it")
    source = s.add_mutually_exclusive_group(required=True)
    source.add_argument("--preset")
    source.add_argument("--spec", help="JSON file with a sound spec, - for stdin")
    s.add_argument("--out", required=True, help="output folder")
    s.add_argument("--name", help="file name without extension; default: the preset name")
    s.add_argument("--seed", type=int)
    s.add_argument("--variations", type=int)
    s.add_argument("--vary", type=float)
    s.add_argument("--pitch", type=float, help="semitones")
    s.add_argument("--length", type=float, help="time factor")
    s.add_argument("--set", action="append", metavar="PATH=VALUE", help="override, repeatable")
    s.add_argument("--force", action="store_true", help="replace files that soundlab did not make")
    s = sub.add_parser("batch", help="make many sounds from a JSON file")
    s.add_argument("file", help="JSON file, - for stdin")
    s.add_argument("--out", required=True, help="output folder")
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("inspect", help="measure WAV files and read their recipe")
    s.add_argument("files", nargs="+")
    s = sub.add_parser("csharp", help="write a typed C# player for a folder of sounds")
    s.add_argument("--sounds", required=True, help="folder inside the Godot project")
    s.add_argument("--out", required=True, help=".cs file")
    s.add_argument("--namespace")
    s.add_argument("--force", action="store_true")
    return p


def run(argv):
    a = build_parser().parse_args(argv)
    if a.command == "list":
        return {"presets": {n: {"category": s["category"], "loop": "loop" in s, "about": s["description"]} for n, s in presets().items()}}
    if a.command == "schema":
        return schema()
    if a.command == "show":
        return {"preset": a.preset, "spec": get_preset(a.preset)}
    if a.command in ("generate", "batch"):
        from .jobs import run_jobs
    if a.command == "generate":
        job = {k: getattr(a, k) for k in ("name", "preset", "seed", "variations", "vary", "pitch", "length")}
        job["spec"] = load_json(a.spec) if a.spec else None
        job["set"] = parse_set(a.set)
        if a.spec and not a.name:
            raise SoundError("--name is required with --spec")
        return {"files": run_jobs([job], Path(a.out), a.force)}
    if a.command == "batch":
        data = load_json(a.file)
        jobs = data.get("sounds") if isinstance(data, dict) else data
        if not isinstance(jobs, list) or not jobs:
            raise SoundError("batch: expected {\"sounds\": [job, ...]} or a non-empty list of jobs")
        return {"files": run_jobs(jobs, Path(a.out), a.force)}
    if a.command == "inspect":
        from .analysis import inspect
        return {"files": [inspect(Path(f)) for f in a.files]}
    from .godot import make_csharp
    return make_csharp(Path(a.sounds), Path(a.out), a.namespace, a.force)


def main(argv=None):
    try:
        result = {"ok": True, **run(argv)}
    except (SoundError, OSError, ValueError, OverflowError, RecursionError) as e:
        result = {"ok": False, "error": str(e)}
    print(json.dumps(result, indent=2))  # ASCII only, safe in every Windows console
    return 0 if result["ok"] else 1
