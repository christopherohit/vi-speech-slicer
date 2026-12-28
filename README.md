# Vi Speech Slicer

Turn long Vietnamese speech recordings and timestamped transcripts into aligned PCM clips. One run produces matching file lists for acoustic training, pitch extraction and text alignment.

The default pipeline runs offline with Python 3.10+ and the standard library. It preserves Vietnamese tone marks and the original channel count, sample width and sample rate. It does not perform speech recognition or require model weights.

## Try it with synthetic audio

Run these commands from the repository root in a UTF-8 terminal. The example generates eight seconds of silence so you can inspect the boundaries without sharing any recordings.

```sh
python3 - <<'PY'
from pathlib import Path
import wave

folder = Path("example")
folder.mkdir()
with wave.open(str(folder / "sample.wav"), "wb") as audio:
    audio.setparams((1, 2, 16000, 0, "NONE", "PCM"))
    audio.writeframes(bytes(8 * 16000 * 2))
(folder / "sample.txt").write_text(
    "Xin chào buổi sáng.|0|35000000\nTrời hôm nay rất đẹp.|40000000|40000000\n",
    encoding="utf-8",
)
PY
python3 speech_slicer.py example prepared --speaker 2
cat prepared/total_text_aligner.txt
```

Expected output

```text
clips/00001_000001.wav|xin chào buổi sáng.|2
clips/00001_000002.wav|trời hôm nay rất đẹp.|2
```

## Prepare a corpus

Pair each lowercase `.wav` with a UTF-8 `.txt` of the same stem in one flat directory. Each line contains `text|offset|duration`. Both times are integer ticks of 100 nanoseconds. The final field is a duration. For example, `5000000|30000000` selects the interval from 0.5 to 3.5 seconds. Literal pipes inside text are unsupported.

- Set `--minimum 1.5` to include shorter utterances. The default is three seconds, inclusive.
- Use one speaker per run. The default speaker ID is zero.
- Add `--ipa` for phonetic output after installing eSpeak NG with Vietnamese support and the optional Python package `phonemizer`. Plain text mode normalizes Unicode to NFC, lowercases and collapses whitespace.
- Choose a fresh output directory. Missing transcripts, invalid intervals and truncated reads abort the run. Blank text and short segments are skipped.

Clip IDs combine the sorted recording index with the original line number. This keeps overlapping segments distinct. Adding files earlier in sort order changes IDs. Paths in all three lists are relative to the output directory.

| File | Fields in order |
| --- | --- |
| `total_text_aligner.txt` | clip, text, speaker |
| `total_pitch_extractor.txt` | clip, speaker |
| `total_model_train.txt` | clip, text |

## Tests

Run `python3 -m unittest -v` to check sample boundaries, Unicode handling, repeated offsets, missing inputs and output protection. The tests use generated PCM data. The optional phoneme backend requires separate integration testing.
