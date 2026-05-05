#!/usr/bin/env python3
import re
import json
import requests
import argparse
import os
from pathlib import Path
from datetime import datetime

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15"
}

OUTPUT_ROOT = Path(os.getenv("DOUYIN_OUTPUT_DIR", "./downloads"))
VIDEO_DIR = OUTPUT_ROOT / "videos"
VIDEO_ORIGINAL_DIR = VIDEO_DIR / "Original"
VIDEO_EN_DIR = VIDEO_DIR / "EN_Name"
PICTURE_DIR = OUTPUT_ROOT / "pictures"
# No cookies, tokens, or account credentials are required/stored by this script.


def sanitize_filename(name: str, max_len: int = 120) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n]+', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    name = name.strip(' ._')
    return name[:max_len] if name else "douyin"


def sanitize_tag_text(text: str) -> str:
    text = re.sub(r'^#+', '', text or '').strip()
    text = re.sub(r'[\\/:*?"<>|\r\n]+', '_', text)
    text = re.sub(r'\s+', '', text)
    text = text.strip(' ._')
    return text[:30]


def sanitize_desc_text(text: str) -> str:
    text = (text or '').strip()
    text = re.sub(r'[\\/:*?"<>|\r\n]+', '_', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip(' ._')
    return text[:80]


def extract_author(share_text: str) -> str:
    match = re.search(r'【([^】]+)】', share_text)
    if match:
        author = match.group(1).strip()
        author = re.sub(r'的作品\s*$', '', author)
        return sanitize_filename(author, 40) or "unknown"
    return "unknown"


def extract_tags(share_text: str) -> list[str]:
    seen = []
    for raw in re.findall(r'#([^#\s]+)', share_text or ''):
        tag = sanitize_tag_text(raw)
        if tag and tag not in seen:
            seen.append(tag)
    return seen[:8]


def extract_share_fallback_desc(share_text: str) -> str:
    text = share_text.split('http', 1)[0]
    text = re.sub(r'^\s*\d+(?:\.\d+)?\s*', '', text)
    text = re.sub(r'^(复制打开抖音，看看|打开抖音，看看|抖音，看看|看看)\s*', '', text)
    text = re.sub(r'【[^】]+】', '', text)
    text = re.sub(r'#[^#\s]+', ' ', text)
    text = re.sub(r'[，。！!？?：:]+$', '', text).strip()
    return sanitize_desc_text(text)


def extract_share_title(share_text: str) -> str:
    match = re.search(r'【([^】]+)】', share_text)
    if match:
        title = match.group(1).strip()
        title = re.sub(r'的作品\s*$', '', title)
        return title or "douyin"

    fallback = share_text.split('http', 1)[0]
    fallback = re.sub(r'^\s*\d+(?:\.\d+)?\s*', '', fallback)
    fallback = re.sub(r'^(复制打开抖音，看看|打开抖音，看看|抖音，看看|看看)\s*', '', fallback)
    fallback = re.sub(r'[，。！!？?：:]+$', '', fallback).strip()
    fallback = sanitize_filename(fallback)
    return fallback or "douyin"


def resolve_video_id(share_text: str) -> str:
    urls = re.findall(r'https?://[^\s]+', share_text)
    if not urls:
        raise ValueError("未找到分享链接")
    short_url = urls[0]
    resp = requests.get(short_url, headers=HEADERS, allow_redirects=True, timeout=30)
    resp.raise_for_status()
    final_url = resp.url
    return final_url.split("?")[0].rstrip("/").split("/")[-1]


def fetch_music_url(music_mid: str) -> str | None:
    if not music_mid:
        return None
    url = f"https://www.iesdouyin.com/aweme/v1/music/detail/?music_id={music_mid}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if not resp.ok:
        return None
    try:
        data = resp.json()
    except Exception:
        return None
    music_info = data.get("music_info") or {}
    play_url = music_info.get("play_url") or {}
    url_list = play_url.get("url_list") or []
    return url_list[0] if url_list else None


def fetch_item_data(video_id: str) -> dict:
    api_url = f"https://www.iesdouyin.com/web/api/v2/aweme/iteminfo/?item_ids={video_id}"
    api_resp = requests.get(api_url, headers=HEADERS, timeout=30)
    if api_resp.ok:
        try:
            data = api_resp.json()
            item_list = data.get("item_list") or []
            if item_list:
                return item_list[0]
        except Exception:
            pass

    page_url = f"https://www.iesdouyin.com/share/video/{video_id}"
    html = requests.get(page_url, headers=HEADERS, timeout=30).text
    match = re.search(r'window\._ROUTER_DATA\s*=\s*(.*?)</script>', html, re.S)
    if not match:
        raise Exception("解析失败")
    data = json.loads(match.group(1))
    loader = data["loaderData"]
    key = next(k for k in loader if "video_(id)" in k or "note_(id)" in k)
    return loader[key]["videoInfoRes"]["item_list"][0]


def build_video_original_stem(share_text: str, desc: str, video_id: str, timestamp_text: str) -> str:
    author = sanitize_filename(extract_author(share_text), 40) or "douyin"
    desc_text = sanitize_desc_text(desc) or extract_share_fallback_desc(share_text) or "douyin"
    tags = [format_tag_for_original(tag) for tag in extract_tags(share_text)]
    tags = [tag for tag in tags if tag]
    parts = [author, desc_text]
    if tags:
        parts.append(".".join(tags))
    parts.append(timestamp_text)
    stem = "_".join([p for p in parts if p])
    stem = re.sub(r'\s+', '', stem)
    return sanitize_filename(stem, 180) or f"douyin_{video_id}_{timestamp_text}"


def build_video_en_stem(video_id: str, timestamp_text: str) -> str:
    return f"{video_id}_{timestamp_text}"


def get_douyin_item(share_text: str) -> dict:
    video_id = resolve_video_id(share_text)
    item = fetch_item_data(video_id)
    title = extract_share_title(share_text)
    desc = item.get("desc") or ""

    images = []
    if item.get("images"):
        for image in item.get("images", []):
            url_list = image.get("url_list") or []
            if url_list:
                images.append(url_list[0])
    elif item.get("image_post_info", {}).get("images"):
        for image in item.get("image_post_info", {}).get("images", []):
            display = image.get("display_image", {})
            url_list = display.get("url_list") or []
            if url_list:
                images.append(url_list[0])

    video_url = None
    video = item.get("video") or {}
    play_addr = video.get("play_addr") or {}
    url_list = play_addr.get("url_list") or []
    if url_list:
        candidate = url_list[0].replace("playwm", "play")
        if candidate.startswith("http"):
            video_url = candidate

    item_type = "picture" if images else "video"

    music = item.get("music") or {}
    music_url = None
    play_url = music.get("play_url") or {}
    play_url_list = play_url.get("url_list") or []
    if play_url_list:
        music_url = play_url_list[0]
    if not music_url:
        music_url = fetch_music_url(str(music.get("mid") or ""))

    return {
        "video_id": video_id,
        "title": title,
        "desc": desc,
        "type": item_type,
        "video_url": video_url,
        "images": images,
        "music_url": music_url,
    }


def download_video(video_url: str, share_text: str, desc: str, video_id: str) -> dict:
    VIDEO_ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_EN_DIR.mkdir(parents=True, exist_ok=True)
    timestamp_dt = datetime.now()
    timestamp_text = timestamp_dt.strftime("%Y-%m-%d.%H%M%S")
    original_name = build_video_original_stem(share_text, desc, video_id, timestamp_text) + ".mp4"
    en_name = build_video_en_stem(video_id, timestamp_text) + ".mp4"
    original_path = VIDEO_ORIGINAL_DIR / original_name
    en_path = VIDEO_EN_DIR / en_name

    with requests.get(video_url, headers=HEADERS, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(original_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)

    with open(original_path, "rb") as src, open(en_path, "wb") as dst:
        while True:
            chunk = src.read(1024 * 256)
            if not chunk:
                break
            dst.write(chunk)

    return {
        "original_path": original_path,
        "en_path": en_path,
        "timestamp": timestamp_text,
    }


def download_pictures(image_urls: list[str], title: str, video_id: str, desc: str, music_url: str | None = None) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = sanitize_filename(title)
    folder = PICTURE_DIR / f"{safe_title}_{video_id}_{timestamp}"
    folder.mkdir(parents=True, exist_ok=True)

    for idx, image_url in enumerate(image_urls, start=1):
        out_path = folder / f"{idx:02d}.jpg"
        with requests.get(image_url, headers=HEADERS, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            with open(out_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        f.write(chunk)

    text_path = folder / 'text.txt'
    with open(text_path, 'w', encoding='utf-8') as f:
        f.write(desc or title)

    if music_url:
        music_filename = f"{safe_title}_{video_id}_{timestamp}.mp3"
        music_path = folder / music_filename
        with requests.get(music_url, headers=HEADERS, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            with open(music_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        f.write(chunk)

    return folder


def main():
    parser = argparse.ArgumentParser(description="抖音无水印视频/图文解析下载工具")
    parser.add_argument("--link", type=str, required=True, help="抖音分享链接或分享文本")
    parser.add_argument("--download", action="store_true", help="直接下载到对应文件夹")
    args = parser.parse_args()

    try:
        info = get_douyin_item(args.link)

        print("\n解析结果：")
        print("作品ID:", info["video_id"])
        print("标题:", sanitize_filename(info["title"]))
        print("类型:", info["type"])
        if info["type"] == "video":
            print("无水印地址:", info["video_url"])
        else:
            print("图片数量:", len(info["images"]))

        if args.download:
            if info["type"] == "video":
                saved = download_video(info["video_url"], args.link, info.get("desc", ""), info["video_id"])
                print("Original 已下载到:", saved["original_path"])
                print("EN_Name 已下载到:", saved["en_path"])
            else:
                saved = download_pictures(info["images"], info["title"], info["video_id"], info.get("desc", ""), info.get("music_url"))
                print("已下载到:", saved)

    except Exception as e:
        print("解析失败:", str(e))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
