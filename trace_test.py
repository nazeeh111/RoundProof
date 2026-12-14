"""Trace regressions for the published RP1 records. No native entry is loaded."""

import hashlib
import json
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import example
from check import Session


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = Session()
        cls.addClassCleanup(cls.session.close)

    def test_published_entries_and_return_bits(self):
        for target, bad in (("log1pmx", 0x380005A4), ("expm1mx", 0x38000422)):
            for style in ("sampled", "tight"):
                for mode in ("fast", "off"):
                    with self.subTest(target=target, style=style, mode=mode):
                        data = example.verified_trace(self.session, target, mode, bad, style=style)
                        self.assertTrue(data["risk"])
                        self.assertTrue(data["recorded"]["fallback"])
                        self.assertFalse(data["recorded"]["missed_risk"])
                        self.assertTrue(data["recorded"]["matches_reference"])
                        self.assertEqual(
                            abs(int(data["cubic_bits"], 16) - int(data["reference_bits"], 16)), 1
                        )
                        folder = example.ROOT / "proofs" / ("tight" if style == "tight" else "")
                        base = folder / f"{target}-{mode}"
                        for ext, field in (
                            (".bin", "entry_sha256"),
                            (".json", "certificate_sha256"),
                        ):
                            self.assertEqual(
                                data["rp1"][field],
                                hashlib.sha256(base.with_suffix(ext).read_bytes()).hexdigest(),
                            )
                        graph = json.loads(base.with_suffix(".json").read_bytes())["graph"]
                        for bits in (example.LO, example.END - 1):
                            result = example.point(graph, bits)
                            self.assertTrue(result["recorded"]["matches_reference"])
                            self.assertNotIn("trial", result)

    def test_radius_boundary_and_risk_without_a_wrong_return(self):
        for target, boundary in (("log1pmx", 0x3827B675), ("expm1mx", 0x38206308)):
            with self.subTest(target=target):
                folder = example.ROOT / "proofs/tight"
                graph = json.loads((folder / f"{target}-fast.json").read_bytes())["graph"]
                data = example.point(graph, boundary, graph[2] - 1)
                self.assertEqual(abs(data["bin_delta"]), graph[2])
                self.assertTrue(data["recorded"]["fallback"])
                self.assertTrue(data["trial"]["matches_reference"])
                self.assertTrue(data["trial"]["missed_risk"])
                self.assertFalse(data["trial"]["certified"])

    def test_featured_correction_and_inclusive_bin(self):
        args = self.session, "log1pmx", "fast", 0x380005A4
        data = example.verified_trace(*args, style="tight", trial_radius=40)
        self.assertEqual(data["guard_bin"], 32809)
        self.assertEqual(data["bin_delta"], 41)
        self.assertEqual(data["recorded"]["return_bits"], "0xb0000a9d")
        self.assertEqual(data["trial"]["return_bits"], "0xb0000a9e")
        self.assertFalse(data["trial"]["matches_reference"])
        self.assertTrue(data["trial"]["missed_risk"])
        edge = example.verified_trace(*args, style="tight", trial_radius=41)
        self.assertTrue(edge["trial"]["fallback"])
        self.assertEqual(data["recorded"], edge["recorded"])
        self.assertEqual(data["rp1"], edge["rp1"])

    def test_changed_certificate_never_receives_a_trace(self):
        original = example.ROOT / "proofs/log1pmx-fast"
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "proofs").mkdir()
            out = root / "proofs/log1pmx-fast"
            out.with_suffix(".bin").write_bytes(original.with_suffix(".bin").read_bytes())
            out.with_suffix(".json").write_bytes(original.with_suffix(".json").read_bytes() + b" ")
            with (
                patch.object(example, "ROOT", root),
                self.assertRaisesRegex(ValueError, "certificate mismatch"),
            ):
                example.verified_trace(self.session, "log1pmx", "fast", example.LO)

    def test_bounds_and_exact_halfway_rounding(self):
        for x in (example.LO - 1, example.END, True):
            with self.assertRaises(ValueError):
                example.point([], x)
        for r in (-1, 2048, 0.5, False):
            with self.assertRaises(ValueError):
                example.point([], example.LO, r)
        for sign in (1, -1):
            self.assertEqual(example._rn(sign * Fraction(9, 8), 3), sign)
            self.assertEqual(example._rn(sign * Fraction(11, 8), 3), sign * Fraction(3, 2))


if __name__ == "__main__":
    unittest.main()
