import tempfile
import unittest
import wave
from pathlib import Path

from speech_slicer import MANIFESTS, build


class SlicerTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.src = Path(root.name)
        self.out = self.src / "out"
        self.track = self.src / "demo.1.txt"
        with wave.open(str(self.track.with_suffix(".wav")), "wb") as audio:
            audio.setparams((1, 1, 10, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(range(100)))

    def test_offset_and_metadata(self):
        self.track.write_text("skip|0|29999999\n  XIN   CHÀO |5000000|30000000\n", encoding="utf8")
        self.assertEqual(build(self.src, self.out, 4), 1)
        name = "clips/00001_000002.wav"
        with wave.open(str(self.out / name), "rb") as wav:
            self.assertEqual(wav.readframes(50), bytes(range(5, 35)))
        for filename, suffix in zip(MANIFESTS, ("xin chào|4", "4", "xin chào")):
            self.assertEqual((self.out / filename).read_text(), f"{name}|{suffix}\n")

    def test_invalid_input_leaves_no_partial_output(self):
        for line in ["bad", "a|-1|30000000", "a|0|1", "a|90000000|30000000"]:
            with self.subTest(line=line):
                self.track.write_text(line)
                with self.assertRaises(ValueError):
                    build(self.src, self.out)
                self.assertFalse(self.out.exists())

    def test_missing_sidecar(self):
        with self.assertRaises(FileNotFoundError):
            build(self.src, self.out)
        self.assertFalse(self.out.exists())

    def test_existing_target(self):
        with self.assertRaises(FileExistsError):
            build(self.src, self.src)

    def test_same_time_different_rows(self):
        self.track.write_text("one|0|30000000\ntwo|0|30000000\n")
        self.assertEqual(build(self.src, self.out), 2)
        self.assertEqual(len(list((self.out / "clips").glob("*.wav"))), 2)
