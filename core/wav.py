import json
import struct

from .models import SR, SoundError

SOFTWARE = "soundlab"


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2)


def write_wav(path, audio, loop, recipe):
    import numpy as np

    channels, n = audio.shape
    pcm = np.round(np.clip(audio, -1, 1) * 32767).astype("<i2").T.tobytes()
    body = b"WAVE" + chunk(b"fmt ", struct.pack("<HHIIHH", 1, channels, SR, SR * channels * 2, channels * 2, 16))
    if loop:  # sampler chunk: one endless forward loop, the last sample is included
        body += chunk(b"smpl", struct.pack("<9I", 0, 0, 10 ** 9 // SR, 60, 0, 0, 0, 1, 0) + struct.pack("<6I", 0, 0, 0, n - 1, 0, 0))
    body += chunk(b"data", pcm)
    comment = json.dumps(recipe, separators=(",", ":")).encode("ascii") + b"\0"
    body += chunk(b"LIST", b"INFO" + chunk(b"ISFT", SOFTWARE.encode() + b"\0") + chunk(b"ICMT", comment))
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def read_chunks(path, *, metadata_only=False):
    """Read RIFF chunks, skipping PCM for catalog and ownership checks."""
    chunks = {}
    with path.open("rb") as stream:
        end = stream.seek(0, 2)
        stream.seek(0)
        header = stream.read(12)
        if header[:4] != b"RIFF" or header[8:] != b"WAVE":
            raise SoundError(f"{path} is not a WAV file")

        def walk(limit, info=False):
            while stream.tell() + 8 <= limit:
                tag, size = struct.unpack("<4sI", stream.read(8))
                stop = stream.tell() + size
                if stop > limit:
                    raise SoundError(f"{path}: damaged WAV chunk")
                if tag == b"LIST" and not info and size >= 4:
                    if stream.read(4) == b"INFO":
                        walk(stop, True)
                elif info and tag in (b"ISFT", b"ICMT"):
                    chunks[tag] = stream.read(size)
                elif not info and (not metadata_only or tag == b"smpl"):
                    chunks[tag] = stream.read(size)
                stream.seek(stop + size % 2)

        walk(end)
    return chunks


def owned(chunks):
    return chunks.get(b"ISFT", b"").rstrip(b"\0") == SOFTWARE.encode()


def recipe_from(chunks):
    if owned(chunks) and b"ICMT" in chunks:
        recipe = json.loads(chunks[b"ICMT"].rstrip(b"\0"))
        if not isinstance(recipe, dict):
            raise SoundError("Invalid soundlab recipe")
        return recipe
    return None


def has_loop(chunks):
    return len(chunks.get(b"smpl", b"")) >= 60 and struct.unpack_from("<I", chunks[b"smpl"], 28)[0] > 0


def variation_base(path, recipe):
    """Match explicit variation metadata, or the unsuffixed name in legacy recipes."""
    if not recipe or not isinstance(recipe.get("name"), str):
        return None
    base = recipe["name"].split("/")[-1]
    index = recipe.get("variation")
    if type(index) is int and 1 <= index <= 99:
        return base if path.stem == f"{base}_{index:02d}" else None
    if "schema_version" not in recipe and path.stem[:-3] == base:
        suffix = path.stem[-3:]
        if suffix.startswith("_") and suffix[1:].isdigit():
            return base
    return None
