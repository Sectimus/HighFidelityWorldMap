import http.client
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hfwm.infra import http as H  # noqa: E402
from hfwm.pipeline import downloads as D  # noqa: E402


class Resp:
    def __init__(self, b):
        self.b = b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, *a):
        return self.b


class TileDownloadTests(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(H.time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def test_incomplete_read_then_success(self):
        seq = [http.client.IncompleteRead(b"x"), Resp(b"data")]

        def f(*a, **k):
            r = seq.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        with mock.patch.object(H, "urlopen", f):
            self.assertEqual(H.fetch_url("http://x/"), b"data")

    def test_404_not_retried(self):
        n = []

        def f(*a, **k):
            n.append(1)
            raise HTTPError("u", 404, "nf", {}, None)
        with mock.patch.object(H, "urlopen", f), self.assertRaises(HTTPError):
            H.fetch_url("http://x/")
        self.assertEqual(len(n), 1)

    def test_persistent_failure_exits_and_names_fdid(self):
        def dl(fdid, cache):
            if fdid == 7:
                raise OSError("boom")
            p = cache / f"{fdid}.blp"
            p.write_bytes(b"x")
            return p
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(D, "download_casc_cached", dl), \
                mock.patch("sys.stderr") as err:
            with self.assertRaises(SystemExit):
                D.download_tiles({6, 7}, Path(d), "minimap")
            self.assertTrue((Path(d) / "6.blp").exists())
        out = "".join(c.args[0] for c in err.write.call_args_list)
        self.assertIn("7: OSError: boom", out)


if __name__ == "__main__":
    unittest.main()
