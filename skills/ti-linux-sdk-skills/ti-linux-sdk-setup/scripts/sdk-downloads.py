#!/usr/bin/env python3
"""Download one explicitly selected TI artifact after verifying its SHA-256."""

import argparse
import hashlib
import http.client
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


APPROVED_HOSTS = frozenset({"dr-download.ti.com", "software-dl.ti.com"})
CHUNK_SIZE = 128 * 1024
MAX_ATTEMPTS = 3
PROGRESS_INTERVAL = 5


class DownloadError(Exception):
    """The artifact could not be safely downloaded."""


class TransientDownloadError(DownloadError):
    """A network failure or truncated response worth retrying."""


def validate_url(url):
    """Accept only HTTPS URLs whose whole netloc is an approved TI host (no userinfo, no port)."""
    if not url or any(ord(c) <= 32 or ord(c) >= 127 or c == "\\" for c in url):
        raise DownloadError("URL contains invalid characters")
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme.lower() != "https" or parts.netloc.lower() not in APPROVED_HOSTS:
            raise DownloadError("URL must be HTTPS on an approved TI download host")
    except ValueError as exc:
        raise DownloadError("invalid URL") from exc
    return url


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def looks_like_html(data):
    prefix = data.lstrip(b"\xef\xbb\xbf\x00\t\r\n ").lower()
    return prefix.startswith((b"<!doctype html", b"<html", b"<head", b"<body", b"<form"))


def byte_counts(size, expected):
    return f"received {size} bytes; expected {expected if expected is not None else 'unknown'} bytes"


def is_transient(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 429) or 500 <= exc.code <= 599
    return isinstance(exc, (OSError, EOFError, http.client.HTTPException))


def download_attempt(opener, request, checksum, destination):
    temp_path = None
    size = 0
    expected = None
    try:
        with opener.open(request, timeout=60) as response:
            validate_url(response.geturl())
            if response.status != 200:
                raise DownloadError(f"unexpected HTTP status: {response.status}")
            if response.headers.get_content_type().lower() in {"text/html", "application/xhtml+xml"}:
                raise DownloadError("server returned HTML instead of an artifact")
            length = response.headers.get("Content-Length", "")
            expected = int(length) if length.isdigit() else None
            digest = hashlib.sha256()
            with tempfile.NamedTemporaryFile(prefix=".sdk-download-", dir=destination.parent,
                                             delete=False) as output:
                temp_path = output.name
                last_progress = time.monotonic()
                while chunk := response.read(CHUNK_SIZE):
                    if size == 0 and looks_like_html(chunk[:4096]):
                        raise DownloadError("server returned HTML instead of an artifact")
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
                    now = time.monotonic()
                    if now - last_progress >= PROGRESS_INTERVAL:
                        print(f"Download progress: {byte_counts(size, expected)}", file=sys.stderr, flush=True)
                        last_progress = now
        if expected is not None and size < expected:
            raise TransientDownloadError(f"download truncated ({byte_counts(size, expected)})")
        if not size or (expected is not None and size != expected):
            raise DownloadError(f"unexpected download length ({byte_counts(size, expected)})")
        if digest.hexdigest() != checksum.lower():
            raise DownloadError("SHA-256 mismatch")
        try:
            os.link(temp_path, destination)  # fails if the destination exists, even as a symlink
        except FileExistsError as exc:
            raise DownloadError("destination already exists") from exc
    except DownloadError:
        raise
    except Exception as exc:
        cls = TransientDownloadError if is_transient(exc) else DownloadError
        raise cls(f"download failed: {exc} ({byte_counts(size, expected)})") from exc
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError as exc:
                print(f"Could not remove partial download {temp_path}: {exc}", file=sys.stderr)


def download(url, checksum, destination):
    """Stream a verified download into a new destination without replacing files."""
    validate_url(url)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", checksum or ""):
        raise DownloadError("SHA-256 must be exactly 64 hexadecimal characters")
    destination = Path(destination)
    if os.path.lexists(destination):
        raise DownloadError("destination already exists")

    opener = urllib.request.build_opener(SafeRedirectHandler())
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return download_attempt(opener, request, checksum, destination)
        except TransientDownloadError as exc:
            if attempt == MAX_ATTEMPTS:
                raise DownloadError(f"{exc}; giving up after {MAX_ATTEMPTS} attempts") from exc
            print(f"{exc}; retrying from scratch ({attempt + 1}/{MAX_ATTEMPTS})", file=sys.stderr, flush=True)
            time.sleep(attempt)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="HTTPS URL on an approved TI download host")
    parser.add_argument("sha256", help="trusted 64-hex SHA-256 checksum")
    parser.add_argument("destination", help="new destination file; existing files are never overwritten")
    args = parser.parse_args(argv)
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # cleanup runs when the user cancels
    try:
        download(args.url, args.sha256, args.destination)
    except DownloadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("download interrupted", file=sys.stderr)
        return 130
    print(f"Verified download saved to {args.destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
