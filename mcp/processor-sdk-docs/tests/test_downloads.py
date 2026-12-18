#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""Offline tests for TI release download discovery."""
import asyncio
import html
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

import httpx

spec = importlib.util.spec_from_file_location("sdk_docs_server", Path(__file__).resolve().parents[1] / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)
TOOL = "PROCESSOR-SDK-LINUX-AM62X"
SHA = "a" * 64


def page(version="12.02.00.07.05", latest=True, cards=None):
    groups = [{"label": "v12x", "children": [
        {"value": f"{TOOL}/12.02.00.07.05", "label": "12.02.00.07.05 (Dec 15, 2026)"},
        {"value": f"{TOOL}/12.01.00.05.03", "label": "12.01.00.05.03 (Jul 31, 2026)"},
    ]}]
    selector = html.escape(json.dumps(groups), quote=True)
    if cards is None:
        cards = card("image.wic.xz", SHA) + card("Snapshot", None, "https://software-dl.ti.com/cicd")
    return f'''<div id="descriptionData"><h1>{TOOL}</h1></div>
    <ti-filter-list selected-value="{TOOL}/{version}" items="{selector}"></ti-filter-list>
    <div id="versionData">{"<ti-chip>Latest version</ti-chip>" if latest else ""}
    <span>Release date: Dec 15, 2026</span>
    <ti-tab-panel data-lid="downloads"><section><div class="u-divide-y">
    {cards}</div></section></ti-tab-panel></div>'''


def card(name, digest, url=None):
    url = url or "https://dr-download.ti.com/path/" + name
    checksum = f'<ti-text-copy value="{digest}"></ti-text-copy>' if digest else ""
    return f'''<div class="u-padding-vertical-4"><div><a href="{url}">
        <p><span>{name}</span><span>&nbsp;—&nbsp;123&nbsp;K</span></p></a>
        <div><p>Description &amp; details</p>{checksum}</div></div></div>'''


class ParserTest(unittest.TestCase):
    def test_artifacts_and_snapshot(self):
        result = server._parse_ti_download_page(page(), TOOL)
        self.assertEqual(result["version"], "12.02.00.07.05")
        self.assertTrue(result["latest"])
        self.assertEqual(result["release_date"], "Dec 15, 2026")
        first, second = result["artifacts"]
        self.assertEqual(first["name"], "image.wic.xz")
        self.assertEqual(first["description"], "Description & details")
        self.assertEqual(first["size_display"], "123 K")
        self.assertEqual(first["sha256"], SHA)
        self.assertEqual(first["kind"], "artifact")
        self.assertEqual(second["kind"], "development_link")
        self.assertIsNone(second["sha256"])

    def test_identity_version_and_bad_card(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            server._parse_ti_download_page(page(), "OTHER")
        with self.assertRaisesRegex(ValueError, "different release"):
            server._parse_ti_download_page(page(), TOOL, "12.01.00.05.03")
        with self.assertRaisesRegex(ValueError, "checksum"):
            server._parse_ti_download_page(page(cards=card("bad", "invalid")), TOOL)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            server._parse_ti_download_page(page(cards=card("bad", SHA, "https://evil.example/")), TOOL)
        with self.assertRaisesRegex(ValueError, "selector"):
            server._parse_ti_download_page('<div id="descriptionData"><h1>' + TOOL + '</h1></div>', TOOL)

    def test_duplicate_selectors(self):
        source = page().replace('<div id="versionData">', '<ti-filter-list items="[]"></ti-filter-list><div id="versionData">')
        self.assertEqual(server._parse_ti_download_page(source, TOOL)["version"], "12.02.00.07.05")


class ToolTest(unittest.IsolatedAsyncioTestCase):
    async def test_latest(self):
        fetch = AsyncMock(return_value=page())
        with patch.object(server, "_probe_ti_tool_id", AsyncMock(return_value=TOOL)), \
             patch.object(server, "_fetch_ti_versions", AsyncMock()) as versions, \
             patch.object(server, "_fetch_ti_release_page", fetch):
            out = json.loads(await server.ti_processor_sdk_docs_list_downloads("AM62X"))
        versions.assert_not_awaited()
        fetch.assert_awaited_once()
        self.assertTrue(out["latest"])
        self.assertEqual(len(out["artifacts"]), 2)
        self.assertEqual(out["artifacts"][0]["sha256"], SHA)
        self.assertEqual(out["artifacts"][1]["kind"], "development_link")

    async def test_historical_and_ambiguous(self):
        versions = [{"version": "12_01_00_05_03", "short": "12.01", "release_path": f"{TOOL}/12.01.00.05.03"}]
        responses = [page(), page("12.01.00.05.03", latest=False)]
        with patch.object(server, "_probe_ti_tool_id", AsyncMock(return_value=TOOL)), \
             patch.object(server, "_fetch_ti_versions", AsyncMock(return_value=versions)), \
             patch.object(server, "_fetch_ti_release_page", AsyncMock(side_effect=responses)):
            out = json.loads(await server.ti_processor_sdk_docs_list_downloads("AM62X", "12.01"))
        self.assertEqual(out["version"], "12.01.00.05.03")
        self.assertFalse(out["latest"])
        with patch.object(server, "_probe_ti_tool_id", AsyncMock(return_value=TOOL)), \
             patch.object(server, "_fetch_ti_versions", AsyncMock(return_value=versions * 2)), \
             patch.object(server, "_fetch_ti_release_page", AsyncMock(return_value=page())):
            out = json.loads(await server.ti_processor_sdk_docs_list_downloads("AM62X", "12.01"))
        self.assertIn("ambiguous", out["error"])

    async def test_invalid_response_status(self):
        async def respond(request):
            return httpx.Response(302, headers={"location": "https://evil.example/"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with patch.object(server, "_HTTP_CLIENT", client):
                with self.assertRaises(httpx.HTTPStatusError):
                    await server._fetch_ti_release_page("https://www.ti.com/tool/download/EXAMPLE")

    async def test_errors(self):
        out = json.loads(await server.ti_processor_sdk_docs_list_downloads("../bad"))
        self.assertIn("Invalid device", out["error"])
        with patch.object(server, "_probe_ti_tool_id", AsyncMock(return_value=None)):
            self.assertIn("error", json.loads(await server.ti_processor_sdk_docs_list_downloads("AM62X")))
        with patch.object(server, "_probe_ti_tool_id", AsyncMock(return_value=TOOL)), \
             patch.object(server, "_fetch_ti_release_page", AsyncMock(side_effect=httpx.ConnectError("offline"))):
            self.assertIn("offline", json.loads(await server.ti_processor_sdk_docs_list_downloads("AM62X"))["error"])


if __name__ == "__main__":
    unittest.main()
