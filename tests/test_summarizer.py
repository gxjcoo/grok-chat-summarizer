"""Unit tests for GrokProvider, universal ingestion, prompt builder, and CLI."""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import ingest
import llm
import main as cli_main
import summarizer


class _FakeHTTPResponse:
    def __init__(self, body: bytes):
        self._buf = io.BytesIO(body)

    def read(self) -> bytes:
        return self._buf.read()

    def __iter__(self):
        return iter(self._buf)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestGrokProvider(unittest.TestCase):
    def test_factory_registers_grok_and_xai(self):
        p1 = llm.create_provider("grok", model="grok-3")
        p2 = llm.create_provider("xai", model="grok-3-mini")
        self.assertIsInstance(p1, llm.GrokProvider)
        self.assertIsInstance(p2, llm.GrokProvider)
        self.assertEqual(p1.name(), "grok/grok-3")
        self.assertEqual(p2.name(), "grok/grok-3-mini")

    def test_missing_api_key_raises_clear_error(self):
        with patch.dict(os.environ, {}, clear=True):
            provider = llm.GrokProvider(api_key="", model="grok-3-mini")
            with self.assertRaises(RuntimeError) as ctx:
                provider.complete("hello")
            self.assertIn("XAI_API_KEY", str(ctx.exception))

    def test_complete_sends_expected_request(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["auth"] = req.get_header("Authorization")
            captured["payload"] = json.loads(req.data.decode("utf-8"))
            resp_body = json.dumps({
                "choices": [{"message": {"content": "Summary OK"}}]
            }).encode("utf-8")
            return _FakeHTTPResponse(resp_body)

        provider = llm.GrokProvider(api_key="xai-test-key", model="grok-3-mini")
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            out = provider.complete("Summarize this chat", max_tokens=512, temperature=0.2)

        self.assertEqual(out, "Summary OK")
        self.assertEqual(captured["url"], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer xai-test-key")
        self.assertEqual(captured["payload"]["model"], "grok-3-mini")
        self.assertEqual(captured["payload"]["max_tokens"], 512)
        self.assertEqual(captured["payload"]["temperature"], 0.2)

    def test_stream_complete_parses_sse(self):
        sse_data = (
            b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
            b'data: {"choices":[{"delta":{"content":"Grok!"}}]}\n\n'
            b"data: [DONE]\n\n"
        )
        provider = llm.GrokProvider(api_key="xai-test-key", model="grok-3-mini")
        with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(sse_data)):
            chunks = list(provider.stream_complete("Say hi"))
        self.assertEqual("".join(chunks), "Hello Grok!")


class TestIngest(unittest.TestCase):
    def test_parse_english_chat_txt(self):
        sample = (PROJECT_ROOT / "examples" / "team_chat_en.txt").read_text(encoding="utf-8")
        parsed = ingest.parse_content(sample, title="team_chat_en", ext=".txt")
        self.assertEqual(parsed.source_type, "chat")
        self.assertEqual(parsed.language, "en")
        self.assertEqual(parsed.metadata["msg_count"], 8)
        self.assertEqual(parsed.metadata["active_participants"], 3)
        self.assertIn("2026-12-11 09:30", parsed.time_range)

    def test_parse_chinese_chat_txt(self):
        sample = (PROJECT_ROOT / "examples" / "work_group_zh.txt").read_text(encoding="utf-8")
        parsed = ingest.parse_content(sample, title="work_group_zh", ext=".txt")
        self.assertEqual(parsed.source_type, "chat")
        self.assertEqual(parsed.language, "zh")
        self.assertEqual(parsed.metadata["msg_count"], 6)
        self.assertEqual(parsed.metadata["active_participants"], 3)

    def test_parse_markdown_document(self):
        md = "# Architecture RFC\n\nThis document proposes migrating our pipeline to xAI Grok API.\n\n## Goals\n- Lower latency\n- Streaming output\n"
        parsed = ingest.parse_content(md, title="rfc", ext=".md")
        self.assertEqual(parsed.source_type, "document")
        self.assertEqual(parsed.language, "en")

    def test_parse_json_and_csv_chats(self):
        json_text = json.dumps({
            "name": "Dev Squad",
            "messages": [
                {"timestamp": "10:00", "from": "Alice", "text": "Deploy started"},
                {"timestamp": "10:05", "from": "Bob", "text": ["All ", {"text": "green!"}]},
            ],
        })
        p_json = ingest.parse_content(json_text, ext=".json")
        self.assertEqual(p_json.source_type, "chat")
        self.assertEqual(p_json.title, "Dev Squad")
        self.assertEqual(p_json.metadata["msg_count"], 2)
        self.assertIn("All green!", p_json.text)

        csv_text = "timestamp,sender,message\n09:00,Alice,Hi\n09:01,Bob,Ready\n"
        p_csv = ingest.parse_content(csv_text, title="standup", ext=".csv")
        self.assertEqual(p_csv.source_type, "chat")
        self.assertEqual(p_csv.metadata["msg_count"], 2)


class TestSummarizerAndCLI(unittest.TestCase):
    def test_prompt_routing(self):
        parsed_en = ingest.load_input(str(PROJECT_ROOT / "examples" / "team_chat_en.txt"))
        prompt, style, lang = summarizer.build_file_prompt(parsed_en, style="auto", lang="auto")
        self.assertEqual(style, "work")
        self.assertEqual(lang, "en")
        self.assertIn("## Action Items", prompt)

        prompt_news, style_news, _ = summarizer.build_file_prompt(parsed_en, style="newspaper", lang="en")
        self.assertEqual(style_news, "newspaper")
        self.assertIn("## Headline", prompt_news)

    def test_cli_providers_and_dry_run(self):
        parser = cli_main.build_parser()
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            args = parser.parse_args(["providers"])
            rc = args.func(args)
        self.assertEqual(rc, 0)
        self.assertIn("grok", buf.getvalue())

        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            args = parser.parse_args([
                "file",
                str(PROJECT_ROOT / "examples" / "team_chat_en.txt"),
                "--dry-run",
                "--provider",
                "grok",
            ])
            rc = args.func(args)
        self.assertEqual(rc, 0)
        output = buf2.getvalue()
        self.assertIn("[Dry-Run]", output)
        self.assertIn("provider=grok", output)

    def test_cli_file_export_markdown_with_mocked_llm(self):
        parser = cli_main.build_parser()
        with tempfile.TemporaryDirectory() as tmpdir:
            out_md = Path(tmpdir) / "summary.md"
            with patch("llm.complete", return_value="## Overview\nMocked Grok summary."):
                buf = io.StringIO()
                with patch("sys.stdout", buf):
                    args = parser.parse_args([
                        "file",
                        str(PROJECT_ROOT / "examples" / "team_chat_en.txt"),
                        "--output",
                        str(out_md),
                    ])
                    rc = args.func(args)
            self.assertEqual(rc, 0)
            self.assertTrue(out_md.exists())
            self.assertIn("Mocked Grok summary.", out_md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
