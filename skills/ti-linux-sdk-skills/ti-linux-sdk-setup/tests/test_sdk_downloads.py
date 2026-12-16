"""Offline tests for the standalone artifact downloader."""

import hashlib
import http.client
import importlib.util
import io
import os
from pathlib import Path
import signal
import tempfile
import unittest
import urllib.error
from email.message import Message
from unittest import mock
import urllib.request


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sdk-downloads.py"
SPEC = importlib.util.spec_from_file_location("sdk_downloads", SCRIPT)
sdk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sdk)
URL = "https://dr-download.ti.com/sdk/installer.bin"
DATA = b"TI artifact\x00binary data"
SHA = hashlib.sha256(DATA).hexdigest()


class Response:
    def __init__(self, data=DATA, status=200, headers=None, url=URL, error=None):
        self.stream = io.BytesIO(data)
        self.status = status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value
        self.url = url
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stream.close()

    def geturl(self):
        return self.url

    def read(self, size):
        if self.error and self.stream.tell():
            raise self.error
        return self.stream.read(size)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.destination = self.directory / "artifact.bin"
        self.opener = mock.Mock()
        patcher = mock.patch.object(sdk.urllib.request, "build_opener", return_value=self.opener)
        patcher.start()
        self.addCleanup(patcher.stop)
        sleep_patcher = mock.patch.object(sdk.time, "sleep")
        self.sleep = sleep_patcher.start()
        self.addCleanup(sleep_patcher.stop)

    def attempt(self, response=None, checksum=SHA, url=URL):
        self.opener.open.return_value = response or Response()
        sdk.download(url, checksum, self.destination)

    def assert_clean(self):
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_success(self):
        self.attempt(Response(headers={"Content-Length": str(len(DATA))}))
        self.assertEqual(self.destination.read_bytes(), DATA)
        self.assertEqual(list(self.directory.iterdir()), [self.destination])
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.get_header("Accept-encoding"), "identity")

    def test_checksum_invalid_and_mismatch(self):
        for checksum in ("", "not-a-checksum", "0" * 64):
            with self.subTest(checksum=checksum), self.assertRaises(sdk.DownloadError):
                self.attempt(checksum=checksum)
            self.assert_clean()

    def test_unsafe_initial_urls(self):
        for url in ("http://dr-download.ti.com/x", "https://dr-download.ti.com.evil.test/x",
                    "https://dr-download.ti.com@evil.test/x", "https://user@dr-download.ti.com/x",
                    "https://dr-download.ti.com:443/x", "https://dr-download.ti.com:/x",
                    "https://dr-download.ti.com\\@evil.test/x", "https://dr-download.ti.com\n.evil.test/x"):
            with self.subTest(url=url), self.assertRaises(sdk.DownloadError):
                self.attempt(url=url)
            self.assert_clean()
        self.opener.open.assert_not_called()

    def test_redirect_handler_checks_every_target(self):
        handler = sdk.SafeRedirectHandler()
        request = urllib.request.Request(URL)
        for target in ("http://dr-download.ti.com/x", "https://evil.test/x",
                       "https://dr-download.ti.com:443/x", "https://evil.test@dr-download.ti.com/x"):
            with self.subTest(target=target), self.assertRaises(sdk.DownloadError):
                handler.redirect_request(request, None, 302, "Found", {}, target)
        redirected = handler.redirect_request(request, None, 302, "Found", {},
                                              "https://software-dl.ti.com/x")
        self.assertEqual(redirected.full_url, "https://software-dl.ti.com/x")

    def test_final_url_is_checked_as_defense_in_depth(self):
        with self.assertRaises(sdk.DownloadError):
            self.attempt(Response(url="https://evil.test/x"))
        self.assert_clean()

    def test_html_response_is_rejected_even_with_matching_checksum(self):
        for data, headers in ((b"<html>login</html>", {}),
                              (b"anything", {"Content-Type": "text/html; charset=utf-8"}),
                              (b" \n<!DOCTYPE html><html>login", {})):
            with self.subTest(data=data), self.assertRaises(sdk.DownloadError):
                self.attempt(Response(data, headers=headers), hashlib.sha256(data).hexdigest())
            self.assert_clean()

    def test_interrupt_removes_partial(self):
        self.opener.open.return_value = Response(error=KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            sdk.download(URL, SHA, self.destination)
        self.assert_clean()

    def test_interrupted_and_truncated_transfers_are_removed(self):
        factories = (lambda: Response(error=http.client.IncompleteRead(b"partial")),
                     lambda: Response(headers={"Content-Length": str(len(DATA) + 10)}))
        for factory in factories:
            with self.subTest(factory=factory):
                self.opener.open.side_effect = lambda *args, **kwargs: factory()
                with self.assertRaises(sdk.DownloadError):
                    sdk.download(URL, SHA, self.destination)
                self.assert_clean()

    def test_error_status_and_empty_transfer(self):
        for response in (Response(status=206), Response(data=b""),
                         Response(headers={"Content-Length": str(len(DATA) - 1)})):
            with self.subTest(response=response), self.assertRaises(sdk.DownloadError):
                self.attempt(response)
            self.assert_clean()

    def test_existing_file_and_dangling_symlink_are_not_overwritten(self):
        self.destination.write_bytes(b"existing")
        with self.assertRaises(sdk.DownloadError):
            self.attempt()
        self.assertEqual(self.destination.read_bytes(), b"existing")
        self.destination.unlink()
        self.destination.symlink_to(self.directory / "missing")
        with self.assertRaises(sdk.DownloadError):
            self.attempt()
        self.assertTrue(self.destination.is_symlink())
        self.opener.open.assert_not_called()


    def test_retry_truncation_starts_fresh_and_reports_counts(self):
        self.opener.open.side_effect = [Response(DATA[:4], headers={"Content-Length": str(len(DATA))}),
                                        Response(headers={"Content-Length": str(len(DATA))})]
        with mock.patch("sys.stderr", new_callable=io.StringIO) as errors:
            sdk.download(URL, SHA, self.destination)
        self.assertEqual(self.destination.read_bytes(), DATA)
        self.assertEqual(list(self.directory.iterdir()), [self.destination])
        self.assertEqual(self.opener.open.call_count, 2)
        self.assertIn(f"received 4 bytes; expected {len(DATA)} bytes", errors.getvalue())
        self.assertIn("retrying from scratch (2/3)", errors.getvalue())
        self.sleep.assert_called_once_with(1)

    def test_retry_timeout_discards_partial_before_fresh_attempt(self):
        seen = []
        def open_attempt(*args, **kwargs):
            seen.append(list(self.directory.iterdir()))
            return Response(error=TimeoutError("timed out")) if len(seen) == 1 else Response()
        self.opener.open.side_effect = open_attempt
        sdk.download(URL, SHA, self.destination)
        self.assertEqual(seen, [[], []])
        self.assertEqual(self.destination.read_bytes(), DATA)
        self.assertEqual(list(self.directory.iterdir()), [self.destination])

    def test_http_error_retry_policy(self):
        for code, calls in ((503, 3), (429, 3), (404, 1)):
            with self.subTest(code=code):
                self.opener.open.reset_mock(side_effect=True)
                self.opener.open.side_effect = lambda *args, **kwargs: (_ for _ in ()).throw(
                    urllib.error.HTTPError(URL, code, "failure", {}, None))
                with self.assertRaises(sdk.DownloadError):
                    sdk.download(URL, SHA, self.destination)
                self.assertEqual(self.opener.open.call_count, calls)
                self.assert_clean()

    def test_retry_network_errors_and_exhaustion(self):
        for error in (TimeoutError("timeout"), urllib.error.URLError(ConnectionResetError("reset")),
                      http.client.IncompleteRead(b"abc", 5)):
            with self.subTest(error=error):
                self.opener.open.reset_mock(side_effect=True)
                self.opener.open.side_effect = [error] * sdk.MAX_ATTEMPTS
                with self.assertRaisesRegex(sdk.DownloadError, "giving up after 3 attempts"):
                    sdk.download(URL, SHA, self.destination)
                self.assertEqual(self.opener.open.call_count, sdk.MAX_ATTEMPTS)
                self.assert_clean()


    def test_permanent_failures_do_not_retry(self):
        cases = [
            (Response(), "0" * 64, URL),
            (Response(b"<html>oops"), SHA, URL),
            (Response(url="https://evil.test/x"), SHA, URL),
            (Response(status=404), SHA, URL),
        ]
        for response, checksum, url in cases:
            with self.subTest(response=response):
                self.opener.open.reset_mock(side_effect=True)
                self.opener.open.return_value = response
                with self.assertRaises(sdk.DownloadError):
                    sdk.download(url, checksum, self.destination)
                self.assertEqual(self.opener.open.call_count, 1)
                self.assert_clean()
        self.sleep.assert_not_called()

    def test_periodic_progress(self):
        with mock.patch.object(sdk.time, "monotonic", side_effect=[0, 6]), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as errors:
            self.attempt(Response(headers={"Content-Length": str(len(DATA))}))
        self.assertIn(f"Download progress: received {len(DATA)} bytes; expected {len(DATA)} bytes",
                      errors.getvalue())



    def test_sigterm_removes_partial(self):
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM))
        response = Response()
        response.read = lambda size: os.kill(os.getpid(), signal.SIGTERM)
        self.opener.open.return_value = response
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(sdk.main([URL, SHA, str(self.destination)]), 130)
        self.assert_clean()

    def test_cli_requires_all_arguments(self):
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as error:
                sdk.main([URL, SHA])
        self.assertEqual(error.exception.code, 2)
        self.assert_clean()


if __name__ == "__main__":
    unittest.main()
