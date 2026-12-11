# Grok Chat & Document Summarizer

[![CI](https://github.com/gxjcoo/grok-chat-summarizer/actions/workflows/ci.yml/badge.svg)](https://github.com/gxjcoo/grok-chat-summarizer/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> **Powered by xAI Grok API** · Zero-bloat Python CLI for turning noisy chat logs (TXT / JSON / JSONL / CSV / stdin / local WeChat DB) and long documents into structured reports, action items, or newspaper-style digests.

[中文文档 (README_CN.md)](./README_CN.md)

## Why This Tool?

Teams and developers drown in chat threads, meeting transcripts, and exported logs. **Grok Chat & Document Summarizer** uses the **xAI Grok API** (with native SSE streaming and zero heavy SDK dependencies) to automatically detect whether your input is a work discussion, a casual group chat, or a technical document—and distill it into clean Markdown, HTML, PDF, or Word reports.

### Key Features

- **Native xAI Grok API First**: Built-in `GrokProvider` (`https://api.x.ai/v1/chat/completions`) with `--stream` SSE output, custom model override (`grok-3-mini`, `grok-3`, etc.), and clear diagnostics.
- **Universal Input Ingestion**: Summarize `.txt`, `.md`, `.json` (Telegram/Slack/custom), `.jsonl`, `.csv`, or `stdin` pipes (`cat notes.md | grok-summarizer file -`).
- **Auto Language & Style Adaptation**:
  - Automatically detects Chinese vs. English input (`--lang auto|zh|en`).
  - Automatically chooses between **Work Report**, **Newspaper Digest**, and **Document Summary** (`--style auto|work|newspaper|doc`).
- **Multi-Provider Fallback**: Supports xAI Grok (default), Anthropic, OpenAI, Gemini, DeepSeek, DashScope, Kimi, MiniMax, and local OpenAI-compatible servers (Ollama / LM Studio).
- **Multi-Format Export**: Export summaries directly to `.md`, `.html`, `.pdf`, or `.docx`.
- **WeChat Local DB Mode (Optional)**: Full backward compatibility for local WeChat database summarization (`register`, `sessions`, `summary`, `daily`) with 7 built-in statistical modules.
- **Zero-Key Dry Run**: Inspect parsed metadata, extracted keywords, estimated prompt tokens, and rendered prompts locally with `--dry-run`.

---

## Quick Start

### 1. Install

```bash
git clone https://github.com/gxjcoo/grok-chat-summarizer.git
cd grok-chat-summarizer
pip install -e .
```

*(Or simply `pip install -r requirements.txt` and run via `python main.py`.)*

### 2. Configure xAI Grok API Key

```bash
cp .env.example .env
```

Edit `.env`:

```env
LLM_PROVIDER=grok
XAI_API_KEY=xai-your-api-key
XAI_MODEL=grok-3-mini
```

Verify your provider configuration:

```bash
grok-summarizer providers
```

### 3. Summarize Any Chat Log or Document

```bash
# Preview parsing & prompt without spending tokens
grok-summarizer file examples/team_chat_en.txt --dry-run

# Stream a structured summary using xAI Grok
grok-summarizer file examples/team_chat_en.txt --stream

# Summarize a Chinese work group and export to HTML
grok-summarizer file examples/work_group_zh.txt --output report.html

# Generate a fun newspaper-style digest for casual group chats
grok-summarizer file examples/team_chat_en.txt --style newspaper --lang en

# Pipe any markdown document or clipboard content via stdin
cat README.md | grok-summarizer file - --type document --model grok-3
```

---

## CLI Reference

| Command | Description |
| --- | --- |
| `grok-summarizer file <path\|->` | Summarize any chat log (`.txt`/`.json`/`.jsonl`/`.csv`), Markdown doc, or `stdin` |
| `grok-summarizer providers` | Show all supported LLM providers, active default, and API key status |
| `grok-summarizer register` | Register a local WeChat `db_storage` directory (optional WeChat mode) |
| `grok-summarizer sessions` | List local WeChat sessions |
| `grok-summarizer summary` | Summarize a specific WeChat session |
| `grok-summarizer daily` | Generate a multi-session daily WeChat report with auto style classification |

### Common Flags for `file`

```text
--title TITLE          Custom report title (defaults to filename)
--type {auto,chat,document}
--style {auto,work,newspaper,doc}
--lang {auto,zh,en}    Output language (defaults to matching input)
--provider PROVIDER    Override LLM_PROVIDER (e.g. grok, openai, anthropic, local)
--model MODEL          Override model name (e.g. grok-3-mini, grok-3)
--stream               Stream tokens live via SSE
--output PATH          Export to .md / .html / .pdf / .docx
--dry-run              Parse input and preview metadata/prompt without calling API
```

---

## Project Structure

```text
.
├── main.py              # CLI entry point (universal file mode + WeChat DB mode)
├── llm.py               # Multi-LLM adapter (native xAI GrokProvider + SSE streaming)
├── ingest.py            # Universal parser for TXT / MD / JSON / JSONL / CSV / stdin
├── summarizer.py        # Structured prompt routing & summarization engine
├── classifier.py        # Automatic work vs. casual chat classifier
├── exporter.py          # Markdown / HTML / PDF / Word exporter
├── report_renderer.py   # Work report & newspaper card renderers
├── stats.py             # 7 statistical modules for WeChat daily reports
├── config.py            # Environment config & bilingual prompt templates
├── examples/            # Sample English & Chinese chat logs
└── tests/               # Unit tests (GrokProvider, ingestion, CLI)
```

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Roadmap

- [x] Native xAI Grok API provider (`grok` / `xai`) with SSE streaming
- [x] Universal chat & document ingestion (`.txt`, `.md`, `.json`, `.jsonl`, `.csv`, `stdin`)
- [x] Bilingual (`en` / `zh`) auto-detection and structured prompts
- [ ] Map-reduce chunked summarization for 100k+ token logs
- [ ] MCP server mode for IDE & agent workflows

---

## License

MIT © [gxjcoo](https://github.com/gxjcoo)
