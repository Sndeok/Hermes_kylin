# Hermes_kylin

Utilities from the Hermes/Kylin local workflow, sanitized for public GitHub usage.

## Douyin video/image downloader

`douyin_video_downloader.py` parses a Douyin share link/share text and can download video or image-post assets.

### Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Usage

Parse only:

```bash
python douyin_video_downloader.py --link "复制打开抖音，看看 ... https://v.douyin.com/xxxx/"
```

Download:

```bash
python douyin_video_downloader.py --link "复制打开抖音，看看 ... https://v.douyin.com/xxxx/" --download
```

By default files are saved under `./downloads`. You can override the output directory:

```bash
DOUYIN_OUTPUT_DIR=/path/to/output python douyin_video_downloader.py --link "..." --download
```

### Privacy / sanitization notes

- No cookies, API keys, access tokens, or account credentials are included.
- Local machine paths were replaced with the configurable `DOUYIN_OUTPUT_DIR` environment variable.
- Downloaded media and `.env` files are ignored by git.

### Disclaimer

Use responsibly and comply with Douyin/TikTok terms, copyright rules, and applicable laws.
