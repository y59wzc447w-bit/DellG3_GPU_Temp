import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app


def completed(stdout="", stderr="", returncode=0):
    return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)


class ReadGpuTests(unittest.TestCase):
    def test_empty_nvidia_smi_output_returns_safe_fallback(self):
        with patch.object(app, "find_smi", return_value="nvidia-smi"), \
             patch.object(app, "smi", return_value=completed()):
            result = app.read_gpu()

        self.assertEqual(
            result,
            (None, "NVIDIA GPU", "nvidia-smi вернул пустой ответ"),
        )

    def test_parses_valid_temperature(self):
        with patch.object(app, "find_smi", return_value="nvidia-smi"), \
             patch.object(
                 app, "smi",
                 return_value=completed("NVIDIA GeForce GTX 1650, 52\n"),
             ):
            result = app.read_gpu()

        self.assertEqual(result[0], 52)
        self.assertEqual(result[1], "NVIDIA GeForce GTX 1650")

    def test_uses_verbose_temperature_when_csv_is_na(self):
        outputs = [
            completed("NVIDIA GeForce GTX 1650, N/A\n"),
            completed("GPU Current Temp                    : 47 C\n"),
        ]
        with patch.object(app, "find_smi", return_value="nvidia-smi"), \
             patch.object(app, "smi", side_effect=outputs):
            result = app.read_gpu()

        self.assertEqual(result[0], 47)
        self.assertEqual(result[1], "NVIDIA GeForce GTX 1650")

    def test_unexpected_error_does_not_crash_overlay(self):
        with patch.object(app, "find_smi", return_value="nvidia-smi"), \
             patch.object(app, "smi", side_effect=ValueError("unexpected data")):
            result = app.read_gpu()

        self.assertIsNone(result[0])
        self.assertEqual(result[1], "NVIDIA GPU")
        self.assertIn("ошибка", result[2].lower())


if __name__ == "__main__":
    unittest.main()
