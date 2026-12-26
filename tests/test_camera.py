import unittest

from vlm_agents_cli.camera import build_ffmpeg_args, classify_source, list_devices


class TestClassifySource(unittest.TestCase):
    def test_kinds(self):
        import tempfile
        from pathlib import Path
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            path = f.name
        try:
            self.assertEqual(classify_source("rtsp://cam/live"), "rtsp")
            self.assertEqual(classify_source("rtsps://cam/live"), "rtsp")
            self.assertEqual(classify_source("/dev/video0"), "device")
            self.assertEqual(classify_source(path), "file")
            self.assertEqual(classify_source(""), "unknown")
        finally:
            Path(path).unlink(missing_ok=True)


class TestFFmpegArgs(unittest.TestCase):
    def test_rtsp_uses_tcp_and_no_re(self):
        args = build_ffmpeg_args("rtsp://cam/live")
        self.assertIn("-rtsp_transport", args)
        self.assertNotIn("-re", args)
        self.assertIn("448:336", " ".join(args))

    def test_file_uses_re(self):
        args = build_ffmpeg_args("/tmp/clip.mp4")
        self.assertIn("-re", args)
        self.assertNotIn("-rtsp_transport", args)

    def test_path_with_spaces_is_single_arg(self):
        args = build_ffmpeg_args("/tmp/my clip.mp4")
        self.assertIn("/tmp/my clip.mp4", args)


class TestListDevices(unittest.TestCase):
    def test_returns_list(self):
        self.assertIsInstance(list_devices(), list)


if __name__ == "__main__":
    unittest.main()