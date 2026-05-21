# Waifu - Generation Pipeline

AI-powered social media content generation pipeline for Instagram and TikTok.

## Overview

Complete automated pipeline for generating, processing, and preparing AI images for social media platforms using RunPod GPU infrastructure.

## Features

- **Batch AI Image Generation** - Generate images via RunPod Stable Diffusion API
- **Intelligent Cropping** - AI-powered smart cropping with MediaPipe
- **Instagram Carousel** - Automated carousel frame generation (6 variants)
- **TikTok Videos** - Automated video rendering with effects
- **Telegram Notifications** - Real-time progress updates with ETA
- **Cost Tracking** - Automatic GPU cost estimation and tracking
- **Cloud-First** - Direct Dropbox upload for generated content
- **Unified Pipeline** - CarouselMaster combines cropping + framing in one step

## Pipeline Scripts

The pipeline consists of numbered scripts that work in sequence:

### Core Pipeline

1. **0.txt2csv.py** - Convert text prompts to CSV format
2. **1.GeneratoreSocial_ottimizzato.py** - Generate AI images via RunPod API (MAIN)
3. **2.Cropping_esteso.py** - AI-powered smart cropping (MediaPipe)
4. **3.Cropping_rapido.py** - Fast geometric cropping
5. **4.CarouselGeneration.py** - Instagram frame generation
6. **6.autorender.py** - TikTok video generation (MoviePy)
7. **8.CarouselMaster.py** - **UNIFIED** crop + frame pipeline (recommended)

### Utility Scripts

- **5.Split-txt.py** - Split large prompt files
- **7.testmodelli_api.py** - Test RunPod API models
- **reorganize_folders.py** - Organize output folders

## Installation

1. Create a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure credentials (see Configuration section)

## Configuration

Create these configuration files in the project directory:

### Required Files

Create `.env` file with:
```bash
DROPBOX_ACCESS_TOKEN=your_dropbox_token
RUNPOD_API_URL=https://your-pod-id-3000.proxy.runpod.net
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_chat_id
GMAIL_USER=your_email@gmail.com
GMAIL_APP_PASSWORD=your_app_password
```

Alternatively, create individual `.txt` files:
- `DROPBOX_ACCESS_TOKEN.txt`
- `RUNPOD_API_URL.txt`
- `TELEGRAM_BOT_TOKEN.txt`
- `TELEGRAM_CHAT_ID.txt`
- `EMAIL_CREDENTIALS.txt`

## Usage

### Quick Start (Recommended)

Use the unified pipeline:
```bash
python3 8.CarouselMaster.py
```

This combines cropping + frame generation in one step (~30% faster).

### Full Pipeline

1. **Prepare prompts:**
```bash
python3 0.txt2csv.py input.txt output.csv
```

2. **Generate images:**
```bash
python3 1.GeneratoreSocial_ottimizzato.py prompts.csv
```

Features:
- Pre-flight cost/time estimation
- Real-time progress dashboard
- Telegram notifications (25% intervals)
- Automatic Dropbox upload
- Timeout detection and recovery

3. **Process for social media:**

Option A - Unified (recommended):
```bash
python3 8.CarouselMaster.py
```

Option B - Separate steps:
```bash
python3 2.Cropping_esteso.py  # AI cropping
python3 4.CarouselGeneration.py  # Frame generation
```

4. **Generate videos (optional):**
```bash
python3 6.autorender.py
```

## Features Detail

### 1. GeneratoreSocial (Main Script)

**v4.0+ Features:**
- RunPod API integration
- Health check with intelligent waiting
- Retry logic with exponential backoff
- Telegram + Email notifications
- Pre-flight check (cost/time estimation)
- Real-time dashboard (ETA, speed, GPU stats)
- Timeout detection and alerts
- Cloud-first Dropbox storage

**Notifications:**
- Pre-flight message with estimates
- Progress at 25%, 50%, 75%, 100%
- Per-prompt completion messages
- Final summary with RunPod link
- Email completion notification

### 8. CarouselMaster (Unified Pipeline)

**Features:**
- AI Mode (MediaPipe) + Fast Mode (geometric)
- 6 carousel variants:
  - Upper body crop
  - Detail 1 (face focus)
  - Lower body crop
  - Detail 2 (artistic detail)
  - Full body
  - Blur background
- In-memory processing (30% faster)
- Color enhancement
- Watermark + logo support
- Pagination overlays

## Output Structure

```
workspace/
├── generated/          # AI generated images
├── cropped/           # Cropped versions
├── frames/            # Carousel frames
└── videos/            # TikTok videos
```

Files are also uploaded to Dropbox automatically.

## Configuration Files Structure

```
Waifu - Generation/
├── .env                           # Environment variables (recommended)
├── requirements.txt              # Dependencies
├── README.md                     # This file
├── CLAUDE.md                     # Development log
│
├── 0.txt2csv.py                  # Prompt converter
├── 1.GeneratoreSocial_ottimizzato.py  # Main generator
├── 2.Cropping_esteso.py          # AI cropping
├── 3.Cropping_rapido.py          # Fast cropping
├── 4.CarouselGeneration.py       # Frame generation
├── 6.autorender.py               # Video rendering
├── 8.CarouselMaster.py           # Unified pipeline
│
└── workspace/                    # Output (gitignored)
```

## Cost Tracking

Default cost: €0.59/hour GPU time
- Pre-flight estimation before generation
- Real-time cost tracking during execution
- Final cost summary in notifications

## Telegram Bot Setup

1. Create bot with @BotFather on Telegram
2. Get bot token
3. Get your chat ID (use @userinfobot)
4. Add to configuration files

## Troubleshooting

**RunPod connection issues:**
- Check API URL is correct
- Verify pod is running
- Check health endpoint: `{API_URL}/sdapi/v1/sd-models`

**Dropbox upload failures:**
- Verify access token is valid
- Check token has write permissions
- Ensure sufficient storage space

**Telegram notifications not working:**
- Verify bot token is correct
- Check chat ID matches your account
- Ensure bot is not blocked

**MediaPipe errors:**
- Install with: `pip install mediapipe==0.10.0`
- Note: Requires numpy<2.0

## Development

See [CLAUDE.md](CLAUDE.md) for:
- Complete development history
- Technical implementation details
- Feature roadmap
- Known limitations

## Performance

- **Image Generation:** ~30-60s per image (depends on RunPod GPU)
- **Cropping (AI):** ~5-10s per image
- **Cropping (Fast):** ~1s per image
- **Carousel Generation:** ~2s per frame set
- **Video Rendering:** ~10-20s per video

## Requirements

- Python 3.8+
- RunPod account with Stable Diffusion pod
- Dropbox account and API access
- Telegram bot (optional but recommended)
- Gmail account with app password (optional)

## Notes

- All scripts support dry-run mode for testing
- Generated content is automatically organized
- Dropbox upload is cloud-first (no local storage required)
- Cost tracking assumes €0.59/hour (adjust in script if needed)

---

**Last Updated:** 2025-11-08
**Version:** 4.0+
**Status:** Production Ready
