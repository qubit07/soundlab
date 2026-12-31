import copy
import re
import tempfile
from contextlib import contextmanager
from shutil import rmtree
from pathlib import Path

from .dsp.renderer import render, render_dimensions
from .models import SR, ENGINE_VERSION, SCHEMA_VERSION, PlannedFile, SoundError
from .presets import get_preset, presets
from .project import project_root
from .schema import JOB, check_keys, in_range, read_spec, to_number
from .transform import transform
from .wav import read_chunks, recipe_from, variation_base, write_wav


def apply_set(spec, path, value):
    node, parts = spec, path.split(".")
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        if isinstance(node, list):
            if not part.isdigit() or int(part) >= len(node):
                raise SoundError(f"set {path}: {part!r} is not an index in 0..{len(node) - 1}")
            part = int(part)
        elif not isinstance(node, dict):
            raise SoundError(f"set {path}: {'.'.join(parts[:i])} is not an object")
        if last:
            node[part] = value
        else:
            if isinstance(node, dict) and node.get(part) is None:
                node[part] = {}
            node = node[part]


def job_number(job, key, default, lo, hi, integer=False):
    value = job.get(key)
    if value is None:
        return default
    value = in_range(to_number(value, key), lo, hi, key)
    if integer:
        if value != int(value):
            raise SoundError(f"{key}: expected an integer")
        return int(value)
    return value


def prepare(job, catalog=None) -> list[PlannedFile]:
    """Validate the job and plan every variation before rendering."""
    check_keys(job, JOB, "job")
    if (job.get("preset") is None) == (job.get("spec") is None):
        raise SoundError("Give exactly one of preset and spec")
    preset = job.get("preset")
    if preset is not None and (not isinstance(preset, str) or not preset):
        raise SoundError("preset: expected a non-empty string")
    if job.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
        raise SoundError("Unsupported recipe schema_version")
    if job.get("engine_version", ENGINE_VERSION) != ENGINE_VERSION:
        raise SoundError("Unsupported recipe engine_version")
    name = preset if job.get("name") is None else job["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]+(/[a-z0-9_]+)*", name):
        raise SoundError(f"name: {name!r} is not valid. {JOB['name']}")
    raw = copy.deepcopy(get_preset(preset, catalog) if preset else job["spec"])
    overrides = job.get("set", {})
    if not isinstance(overrides, dict):
        raise SoundError("set: expected an object of path: value")
    for path, value in overrides.items():
        apply_set(raw, path, value)
    spec = read_spec(raw)
    count = job_number(job, "variations", 1, 1, 99, True)
    seed = job_number(job, "seed", 0, 0, 2 ** 31, True)
    vary = job_number(job, "vary", 0.25 if count > 1 else 0.0, 0, 1)
    pitch = job_number(job, "pitch", 0.0, -48, 48)
    length = job_number(job, "length", 1.0, 0.05, 20)
    index = job_number(job, "variation", None, 1, 99, True)
    if index and count > 1:
        raise SoundError("Use either variation or variations")
    if seed + count - 1 > 2 ** 31:
        raise SoundError("Variation seed exceeds maximum")
    files = []
    for i in range(count):
        # A complete job in the file: generate it again with batch, or edit it.
        recipe = {
            "schema_version": SCHEMA_VERSION, "engine_version": ENGINE_VERSION,
            "name": name, "spec": raw, "seed": seed + i, "vary": vary,
            "pitch": pitch, "length": length,
        }
        variation = i + 1 if count > 1 else index
        stem = name
        if variation:
            recipe["variation"] = variation
            stem += f"_{variation:02d}"
        transformed = transform(spec, pitch, length, vary, seed + i)
        render_dimensions(transformed)
        files.append(PlannedFile(stem, seed + i, recipe, transformed))
    return files


def existing_recipe(path):
    try:
        chunks = read_chunks(path, metadata_only=True)
        return recipe_from(chunks)
    except (SoundError, ValueError):
        return None


def plan_outputs(jobs, out, force):
    catalog = None
    targets = {}
    groups = {}
    for job in jobs:
        if isinstance(job, dict) and job.get("preset") and catalog is None:
            catalog = presets()
        files = prepare(job, catalog)
        name = files[0].recipe["name"]
        partial = job.get("variation") is not None
        if name in groups and (not partial or not groups[name]):
            raise SoundError(f"Several sounds would write the same file group: {name}")
        groups[name] = partial
        for item in files:
            path = out / (item.stem + ".wav")
            if path in targets:
                raise SoundError(f"Several sounds would write the same file: {path}")
            if path.exists() and not force:
                previous = existing_recipe(path)
                if not previous or previous.get("name") != name:
                    raise SoundError(f"{path} belongs to another sound or program. Use --force to replace it.")
            targets[path] = item

    # Scan each affected folder once. Only retire members of a fully replaced group.
    obsolete = []
    for folder in {p.parent for p in targets}:
        if not folder.is_dir():
            continue
        for path in folder.glob("*.wav"):
            if path in targets:
                continue
            stem = path.relative_to(out).with_suffix("").as_posix()
            base = re.sub(r"_[0-9]{2}$", "", stem)
            candidates = {key for key in (stem, base) if groups.get(key) is False}
            if candidates:
                recipe = existing_recipe(path)
                if not recipe or not isinstance(recipe.get("name"), str):
                    continue
                group = recipe["name"]
                if group in candidates and (stem == group or variation_base(path, recipe)):
                    obsolete.append(path)
    return targets, obsolete


class RecoveryError(SoundError):
    """The working directory must be kept for manual recovery."""


@contextmanager
def staging_area(parent):
    work = Path(tempfile.mkdtemp(dir=parent, prefix=".soundlab-"))
    try:
        yield work
    except RecoveryError:
        raise
    except BaseException:
        rmtree(work, ignore_errors=True)
        raise
    else:
        rmtree(work)


def publish(staged, obsolete, work):
    """Restore originals on a failed rename, including obsolete variations."""
    backups = {}
    installed = []
    try:
        for folder in {p.parent for p in staged}:
            folder.mkdir(parents=True, exist_ok=True)
        for path in [*staged, *obsolete]:
            if path.is_file():
                backup = work / f"{len(backups)}.bak"
                path.replace(backup)
                backups[path] = backup
            if path in staged:
                staged[path].replace(path)
                installed.append(path)
    except BaseException:
        failures = []
        for path, backup in backups.items():
            try:
                backup.replace(path)
            except OSError as exc:
                failures.append(f"{backup} -> {path} ({exc})")
        for path in reversed(installed):
            if path not in backups:
                try:
                    path.unlink(missing_ok=True)
                except OSError as exc:
                    failures.append(f"{path} ({exc})")
        if failures:
            raise RecoveryError(f"Rollback incomplete. Files retained in {work}: " + ", ".join(failures))
        raise


def run_jobs(jobs, out, force):
    targets, obsolete = plan_outputs(jobs, out, force)
    parent = next((p for p in (out, *out.parents) if p.is_dir()), None)
    if parent is None:
        raise SoundError(f"No accessible parent directory for {out}")
    result = []
    staged = {}
    roots = {}
    folders = {}
    with staging_area(parent) as work:
        for path, item in targets.items():
            try:
                audio = render(item.spec, item.seed)
            except SoundError as exc:
                raise SoundError(f"{item.stem}: {exc}") from None
            staged[path] = work / f"{len(staged)}.tmp"
            write_wav(staged[path], audio, bool(item.spec.loop), item.recipe)
            if path.parent not in roots:
                folders[path.parent] = path.parent.resolve()
                roots[path.parent] = project_root(path.parent)
            root = roots[path.parent]
            absolute = folders[path.parent] / path.name
            info = {"file": absolute.as_posix(), "seed": item.seed, "duration": round(audio.shape[1] / SR, 3),
                    "channels": len(audio), "loop": bool(item.spec.loop)}
            if root:
                info["res_path"] = "res://" + absolute.relative_to(root).as_posix()
            result.append(info)
            del audio
        publish(staged, obsolete, work)
    return result
