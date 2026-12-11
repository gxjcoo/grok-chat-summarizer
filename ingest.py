"""通用聊天记录与文档解析器 — 支持 TXT / Markdown / JSON / JSONL / CSV / stdin"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


SourceType = Literal["chat", "document"]
LanguageCode = Literal["zh", "en"]

# 常见聊天行格式：
# 1. [2026-12-11 10:05] Alice: Hello
# 2. 2026-12-11 10:05:00 Alice: Hello
# 3. Alice (10:05): Hello
# 4. Alice: Hello (要求行首短名称且后面紧跟冒号，避免误判 Markdown 列表/URL)
_CHAT_LINE_PATTERNS = [
    re.compile(
        r"^\[?(?P<ts>\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?|\d{1,2}:\d{2}(?::\d{2})?)\]?\s+"
        r"(?P<sender>[^:\[\]\n]{1,32}?)\s*[:：]\s*(?P<content>.+)$"
    ),
    re.compile(
        r"^(?P<sender>[^:\[\]()\n]{1,32}?)\s*[\(\[]?(?P<ts>\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?|\d{1,2}:\d{2}(?::\d{2})?)[\)\]]?\s*[:：]\s*(?P<content>.+)$"
    ),
    re.compile(
        r"^(?P<sender>[A-Za-z\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff .\-]{0,24})\s*[:：]\s*(?P<content>.+)$"
    ),
]

_STOPWORDS_EN = {
    "the", "and", "for", "that", "this", "with", "from", "have", "will", "would",
    "there", "their", "about", "which", "when", "what", "your", "just", "into",
    "also", "more", "some", "than", "then", "they", "them", "been", "were", "are",
    "was", "not", "but", "can", "all", "out", "our", "you", "http", "https", "com",
}

_STOPWORDS_ZH = {
    "我们", "你们", "他们", "这个", "那个", "什么", "可以", "没有", "已经", "如果",
    "因为", "所以", "但是", "还是", "或者", "以及", "一个", "一些", "需要", "进行",
    "就是", "不是", "一下", "大家", "今天", "明天", "昨天", "觉得", "应该", "比较",
}


@dataclass
class ParsedInput:
    """统一解析后的输入结构"""
    title: str
    source_type: SourceType
    language: LanguageCode
    text: str
    messages: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    time_range: str = ""


def detect_language(text: str) -> LanguageCode:
    """根据中英文字符比例自动检测主要语言"""
    if not text:
        return "en"
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_chars = len(re.findall(r"[A-Za-z]", text))
    if zh_chars >= 10 and zh_chars * 2 >= en_chars:
        return "zh"
    if zh_chars > 0 and en_chars == 0:
        return "zh"
    return "en"


def extract_keywords(text: str, top_n: int = 8) -> str:
    """从文本中提取高频中英文关键词（无外部依赖）"""
    if not text:
        return ""
    tokens: list[str] = []
    # 英文单词（>=3 字母）
    for w in re.findall(r"[A-Za-z][A-Za-z0-9_\-]{2,}", text):
        wl = w.lower()
        if wl not in _STOPWORDS_EN and not wl.isdigit():
            tokens.append(wl)
    # 中文连续词段（2-4字简单切分）
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        if len(seg) <= 4:
            if seg not in _STOPWORDS_ZH:
                tokens.append(seg)
        else:
            for i in range(0, len(seg) - 1, 2):
                gram = seg[i:i + 2]
                if len(gram) == 2 and gram not in _STOPWORDS_ZH:
                    tokens.append(gram)

    counts = Counter(tokens)
    top = [word for word, _ in counts.most_common(top_n)]
    return ", ".join(top)


def _extract_chat_messages_from_text(raw_text: str) -> list[dict]:
    """尝试将纯文本解析为结构化聊天消息列表"""
    messages: list[dict] = []
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # 跳过 Markdown 标题/代码块/分隔线
        if line.startswith(("#", "```", "---", "===", "|")):
            continue
        matched = None
        for idx, pat in enumerate(_CHAT_LINE_PATTERNS):
            m = pat.match(line)
            if m:
                sender = m.group("sender").strip()
                content = m.group("content").strip()
                ts = m.groupdict().get("ts", "").strip()
                # 第 3 个宽松规则排除 URL/Markdown 字段（如 http: / Note: / Title:）
                if idx == 2 and (
                    sender.lower() in {"http", "https", "mailto", "note", "title", "date", "author", "url", "link"}
                    or content.startswith("//")
                ):
                    continue
                matched = {"timestamp": ts, "sender": sender, "content": content}
                break
        if matched:
            messages.append(matched)
    return messages


def _normalize_record(rec: dict) -> dict | None:
    """将 JSON/CSV 记录归一化为 {timestamp, sender, content}"""
    if not isinstance(rec, dict):
        return None
    sender = (
        rec.get("sender")
        or rec.get("from")
        or rec.get("author")
        or rec.get("user")
        or rec.get("username")
        or rec.get("name")
        or ""
    )
    content = (
        rec.get("content")
        or rec.get("text")
        or rec.get("message")
        or rec.get("body")
        or ""
    )
    # Telegram JSON 的 text 可能是 list
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        content = "".join(parts)
    ts = (
        rec.get("timestamp")
        or rec.get("time")
        or rec.get("date")
        or rec.get("created_at")
        or ""
    )
    content_str = str(content).strip()
    if not content_str:
        return None
    return {
        "timestamp": str(ts).strip(),
        "sender": str(sender).strip() or "Unknown",
        "content": content_str,
    }


def _format_messages(messages: list[dict]) -> str:
    lines = []
    for m in messages:
        ts = f"[{m['timestamp']}] " if m.get("timestamp") else ""
        lines.append(f"{ts}{m['sender']}: {m['content']}")
    return "\n".join(lines)


def _compute_time_range(messages: list[dict]) -> str:
    timestamps = [m["timestamp"] for m in messages if m.get("timestamp")]
    if not timestamps:
        return ""
    if len(timestamps) == 1 or timestamps[0] == timestamps[-1]:
        return timestamps[0]
    return f"{timestamps[0]} ~ {timestamps[-1]}"


def parse_content(
    raw_text: str,
    title: str = "Untitled",
    ext: str = ".txt",
    force_type: str = "auto",
) -> ParsedInput:
    """
    解析任意文本/JSON/JSONL/CSV 内容为统一结构。

    参数：
        raw_text: 原始内容
        title: 标题/文件名
        ext: 扩展名（.txt / .md / .json / .jsonl / .csv）
        force_type: "auto" | "chat" | "document"
    """
    ext = (ext or ".txt").lower()
    messages: list[dict] = []

    if ext == ".json":
        try:
            data = json.loads(raw_text)
            records = []
            if isinstance(data, list):
                records = data
            elif isinstance(data, dict):
                for key in ("messages", "items", "records", "chat", "data"):
                    if isinstance(data.get(key), list):
                        records = data[key]
                        if data.get("name") and title == "Untitled":
                            title = str(data["name"])
                        break
            for rec in records:
                norm = _normalize_record(rec)
                if norm:
                    messages.append(norm)
        except json.JSONDecodeError:
            pass
    elif ext == ".jsonl":
        for line in raw_text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                norm = _normalize_record(rec)
                if norm:
                    messages.append(norm)
            except json.JSONDecodeError:
                continue
    elif ext == ".csv":
        reader = csv.DictReader(io.StringIO(raw_text))
        for row in reader:
            lowered = {k.strip().lower(): v for k, v in row.items() if k}
            norm = _normalize_record(lowered)
            if norm:
                messages.append(norm)
    else:
        messages = _extract_chat_messages_from_text(raw_text)

    non_empty_lines = [ln for ln in raw_text.splitlines() if ln.strip()]
    if force_type in ("chat", "document"):
        source_type: SourceType = force_type  # type: ignore[assignment]
    else:
        # JSON/JSONL/CSV 解析出消息则视为 chat；纯文本需 >=3 条且占非空行 35% 以上
        if ext in (".json", ".jsonl", ".csv") and len(messages) >= 1:
            source_type = "chat"
        elif len(messages) >= 3 and non_empty_lines and (len(messages) / len(non_empty_lines)) >= 0.35:
            source_type = "chat"
        else:
            source_type = "document"

    if source_type == "chat" and messages:
        formatted_text = _format_messages(messages)
        senders = {m["sender"] for m in messages if m.get("sender")}
        time_range = _compute_time_range(messages)
        metadata = {
            "msg_count": len(messages),
            "participant_count": len(senders),
            "active_participants": len(senders),
            "char_count": len(formatted_text),
            "keywords": extract_keywords(formatted_text),
        }
    else:
        formatted_text = raw_text.strip()
        time_range = ""
        metadata = {
            "msg_count": len(non_empty_lines),
            "participant_count": 1,
            "active_participants": 1,
            "char_count": len(formatted_text),
            "keywords": extract_keywords(formatted_text),
        }

    language = detect_language(formatted_text)
    return ParsedInput(
        title=title,
        source_type=source_type,
        language=language,
        text=formatted_text,
        messages=messages if source_type == "chat" else [],
        metadata=metadata,
        time_range=time_range,
    )


def load_input(path_or_dash: str, force_type: str = "auto", title: str = "") -> ParsedInput:
    """从文件路径或标准输入 ('-') 加载并解析内容"""
    if path_or_dash == "-":
        raw_text = sys.stdin.read()
        return parse_content(
            raw_text=raw_text,
            title=title or "stdin",
            ext=".txt",
            force_type=force_type,
        )

    path = Path(path_or_dash)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    if path.is_dir():
        raise IsADirectoryError(f"Expected a file, got directory: {path}")

    raw_text = path.read_text(encoding="utf-8", errors="replace")
    return parse_content(
        raw_text=raw_text,
        title=title or path.stem,
        ext=path.suffix.lower() or ".txt",
        force_type=force_type,
    )
