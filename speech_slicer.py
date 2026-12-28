"""Build aligned speech clips from PCM recordings and timestamped text."""
import argparse
import shutil
import tempfile
import unicodedata
import wave
from decimal import Decimal, InvalidOperation
from pathlib import Path

TICKS = 10_000_000
MANIFESTS = ("total_text_aligner.txt", "total_pitch_extractor.txt", "total_model_train.txt")


def segments(path, minimum):
    with path.open(encoding="utf-8-sig") as source:
        for index, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                text, start, duration = line.rstrip("\r\n").split("|")
                start, duration = int(start), int(duration)
                if start < 0 or duration <= 0:
                    raise ValueError
            except ValueError as exc:
                raise ValueError(f"{path.name}, line {index}: invalid timestamp record") from exc
            text = unicodedata.normalize("NFC", " ".join(text.split())).lower()
            if text and duration >= minimum * TICKS:
                yield index, text, start, start + duration


def clip(audio, dest, start, end):
    rate = audio.getframerate()
    first, last = start * rate // TICKS, end * rate // TICKS
    if first >= last or last > audio.getnframes():
        raise ValueError(f"{dest.name}: interval outside audio or shorter than one frame")
    audio.setpos(first)
    with wave.open(str(dest), "wb") as out:
        out.setparams(audio.getparams()._replace(nframes=last - first))
        remaining = last - first
        while remaining:
            count = min(remaining, 65536)
            frames = audio.readframes(count)
            if len(frames) != count * audio.getnchannels() * audio.getsampwidth():
                raise ValueError("Truncated PCM recording")
            out.writeframesraw(frames)
            remaining -= count


def build(source, target, speaker=0, minimum=Decimal(3), ipa=False):
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Choose a new output directory: {target}")
    if not minimum.is_finite() or minimum < 0 or speaker < 0:
        raise ValueError("Minimum duration and speaker ID must be nonnegative")
    if ipa:
        from phonemizer.backend import EspeakBackend
        backend = EspeakBackend("vi", preserve_punctuation=True, with_stress=True,
                                language_switch="remove-flags")
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=target.parent))
    rows = []
    try:
        (stage / "clips").mkdir()
        for number, path in enumerate(sorted(source.glob("*.wav")), 1):
            with wave.open(str(path), "rb") as audio:
                for line, text, start, end in segments(path.with_suffix(".txt"), minimum):
                    name = f"clips/{number:05d}_{line:06d}.wav"
                    if ipa:
                        text = backend.phonemize([text], strip=True)[0]
                        if not text or any(c in text for c in "|\r\n"):
                            raise ValueError(f"{name}: unusable phoneme sequence")
                    clip(audio, stage / name, start, end)
                    rows.append((f"{name}|{text}|{speaker}", f"{name}|{speaker}", f"{name}|{text}"))
        if not rows:
            raise ValueError("No eligible clips. Check WAV filenames and duration threshold.")
        for filename, column in zip(MANIFESTS, zip(*rows)):
            (stage / filename).write_text("\n".join(column) + "\n", encoding="utf-8")
        stage.rename(target)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--speaker", type=int, default=0)
    parser.add_argument("--minimum", default="3", help="Minimum duration in seconds")
    parser.add_argument("--ipa", action="store_true", help="Use Vietnamese eSpeak phonemes")
    args = parser.parse_args()
    try:
        count = build(args.source, args.target, args.speaker, Decimal(args.minimum), args.ipa)
    except (InvalidOperation, ValueError, OSError, EOFError, wave.Error, ImportError, RuntimeError) as exc:
        parser.error(str(exc) or "Invalid input")
    print(f"Wrote {count} clips to {args.target}")


if __name__ == "__main__":
    main()
