import io
import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from resident import serve


class ResidentTests(unittest.TestCase):
    def test_batch_and_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fake = Mock()
                def generate(text, output, **kwargs):
                    output.write_bytes(bytes(60))
                    if fail and text == "1":
                        raise RuntimeError("bad DAC")
                    return {}
                fake.generate.side_effect = generate
                requests = [dict(id=str(n), text=str(n), output=str(root / f"{n}.wav"),
                                 references=[], seed=42, part_size=300) for n in range(2)]
                reply = io.StringIO()
                monitor = SimpleNamespace(check=lambda: None, samples=[])
                with (self.assertRaisesRegex(RuntimeError, "bad DAC") if fail else nullcontext()):
                    serve(root, map(json.dumps, requests), reply, lambda **kw: fake,
                          lambda: nullcontext(monitor))
                fake.load.assert_called_once_with(root)
                fake.unload.assert_called_once()
                self.assertEqual(fake.generate.call_count, 2)
                self.assertEqual((root / "1.wav").exists(), not fail)
                self.assertEqual(reply.getvalue(), "RC_DONE 0\n" + ("" if fail else "RC_DONE 1\n"))
