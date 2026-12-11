# Grok 通用聊天记录 & 文档总结器

> **原生支持 xAI Grok API** · 轻量级 Python CLI 工具，支持任意聊天记录（TXT / JSON / JSONL / CSV / stdin / 本地微信数据库）与长文档的一键结构化总结、行动项提取、娱乐小报生成与多格式导出。

[English Documentation (README.md)](./README.md)

## 核心特性

- **原生 xAI Grok API 优先**：内置 `GrokProvider`（直连 `https://api.x.ai/v1/chat/completions`），支持 `--stream` SSE 流式输出、`--model` 动态指定（如 `grok-3-mini` / `grok-3`），无需安装臃肿 SDK。
- **通用输入解析**：无需微信数据库即可开箱即用，支持 `.txt`、`.md`、`.json`（Telegram / Slack / 通用格式）、`.jsonl`、`.csv` 以及标准输入管道 `stdin`（`-`）。
- **中英文与风格自动适配**：
  - 根据输入内容自动选择中文或英文输出（`--lang auto|zh|en`）。
  - 自动区分 **工作报告**、**娱乐小报** 与 **技术文档摘要**（`--style auto|work|newspaper|doc`）。
- **多模型兼容**：默认 xAI Grok，同时兼容 Anthropic / OpenAI / Gemini / DeepSeek / 通义千问 / Kimi / MiniMax / Ollama 等本地模型。
- **多格式导出**：支持直接导出为 Markdown (`.md`)、HTML (`.html`)、PDF (`.pdf`)、Word (`.docx`)。
- **本地微信模式完整保留**：兼容原有 `register`、`sessions`、`summary`、`daily` 命令及 7 大统计模块。
- **零成本 `--dry-run` 预览**：不配置 API Key 也可先本地测试解析、关键词提取与 Prompt 效果。

---

## 快速开始

### 1. 安装

```bash
git clone https://github.com/gxjcoo/grok-chat-summarizer.git
cd grok-chat-summarizer
pip install -e .
```

（或直接运行 `pip install -r requirements.txt` 后用 `python main.py` 调用。）

### 2. 配置 xAI Grok API Key

```bash
cp .env.example .env
```

编辑 `.env`：

```env
LLM_PROVIDER=grok
XAI_API_KEY=xai-your-api-key
XAI_MODEL=grok-3-mini
```

检查配置状态：

```bash
grok-summarizer providers
```

### 3. 总结任意聊天记录或文档

```bash
# 本地预览解析结果与 Prompt（不消耗额度）
grok-summarizer file examples/work_group_zh.txt --dry-run

# 使用 Grok API 流式输出结构化摘要
grok-summarizer file examples/work_group_zh.txt --stream

# 总结并导出为 HTML 报告
grok-summarizer file examples/work_group_zh.txt --output report.html

# 生成娱乐报纸风格摘要
grok-summarizer file examples/team_chat_en.txt --style newspaper

# 通过管道总结任意 Markdown 文档
cat README_CN.md | grok-summarizer file - --type document --model grok-3
```

---

## 本地微信数据库模式（可选）

如需分析本机微信本地数据库，可额外安装 `wechat-cli`：

```bash
pip install wechat-cli

# 注册账号
grok-summarizer register --db-dir "C:\Users\xxx\WeChat Files\xxx\db_storage" --purpose "工作号"

# 查看会话与生成日报
grok-summarizer sessions --account-id wx_xxxxxxxx
grok-summarizer daily --account-id wx_xxxxxxxx --output report.pdf
```

---

## 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 免责声明与协议

- 微信本地模式仅读取本机数据库，**不会**发送、修改或删除任何消息，请遵守相关用户协议。
- 本项目基于 [MIT License](./LICENSE) 开源。
