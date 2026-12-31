"""Run with python benchmark.py. All output files live in a temporary project."""
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from core.analysis import inspect
from core.godot import make_csharp
from core.jobs import run_jobs
from core.presets import presets


def measure(label, runs, operation):
    samples = []
    for _ in range(runs):
        start = perf_counter()
        operation()
        samples.append(perf_counter() - start)
    print(f"{label}: median {median(samples):.3f}s (min {min(samples):.3f}s, max {max(samples):.3f}s)")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "project.godot").touch()
        clicks = [{"preset": "ui_click", "name": f"x{i}"} for i in range(100)]
        jobs = [{"preset": name} for name in presets()]
        measure("100 clicks", args.runs, lambda: run_jobs(clicks, root, False))
        measure(f"{len(jobs)} presets", args.runs, lambda: run_jobs(jobs, root, False))
        files = [root / (job["preset"] + ".wav") for job in jobs]
        measure("Inspect presets", args.runs, lambda: [inspect(path) for path in files])
        measure("C# export", args.runs, lambda: make_csharp(root, root / "Sfx.cs", None, False))


if __name__ == "__main__":
    main()
