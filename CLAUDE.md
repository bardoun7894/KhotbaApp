# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

KhotbaApp is a Telegram bot for Friday sermons (Khutbas) with multi-language translation and summarization. It serves two user types:

- **Khatib (Preacher)**: Authorized users who add sermon content, set dates, and publish
- **Musalli (Congregation)**: Any user who views published sermons in their preferred language

### Core Business Rules

- Arabic text is the source of truth for all summaries and translations
- Content is only visible to Musalli after Khatib publishes it
- Each sermon is tied to a specific date
- Translations are cached to minimize API costs

## Architecture

### Data Model

**Khutba** (Sermon):
- id, date, title_ar, text_ar, summary_ar
- status: draft | published
- created_by_khatib_id, created_at, published_at

**KhutbaTranslation**:
- id, khutba_id, language_code
- title_translated, text_full_translated, summary_translated
- created_at

### User Flows

**Khatib Flow**: Private chat → Add content → Set date → Paste Arabic text → Confirm → AI processes (summary + translations) → Save as draft or publish

**Musalli Flow**: Enter bot → Select language → Choose date from published list → View summary or full text

### AI Integration

- Provider: OpenAI API (ChatGPT)
- Single API call produces: Arabic summary + translations for all required languages
- Translations are generated during content addition (MVP) and cached for reuse

### Authorization

- Khatib access is controlled via whitelist of Telegram User IDs
- All non-whitelisted users are treated as Musalli

## Supported Languages

- Arabic (primary/source)
- English
- Urdu
- Additional languages configurable

## Tech Stack

- **Runtime**: Python 3.11+
- **Telegram**: python-telegram-bot v21.3
- **AI**: OpenAI Python SDK v1.35
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **ORM**: SQLAlchemy 2.0 with async support

## Development Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Copy environment file and configure
cp .env.example .env

# Run the bot
python run.py
```

## Project Structure

```
src/
├── bot/
│   ├── handlers/       # Telegram command and callback handlers
│   ├── keyboards/      # Inline keyboard builders
│   └── middleware/     # Auth middleware for khatib verification
├── services/
│   ├── ai_service.py   # OpenAI integration for summarization/translation
│   └── khutba_service.py
├── models/             # SQLAlchemy models
├── config.py           # Environment configuration
└── main.py             # Bot entry point
```

## Environment Variables (Required)

```
TELEGRAM_BOT_TOKEN=
OPENAI_API_KEY=
DATABASE_URL=
KHATIB_USER_IDS=comma,separated,telegram,ids
```

## Key Implementation Notes

- Use Inline Keyboards for all user interactions (language, date, view type selection)
- Show "Please wait" message during AI processing
- Cache all translations - never re-process same content for same language
- Log all add/publish events with timestamps and khatib ID
- Design API-first for future expansion beyond Telegram
