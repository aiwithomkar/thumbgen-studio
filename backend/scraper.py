from __future__ import annotations

"""
Scraper module — 4 jobs:
1. Resolve channel URL → channel ID (yt-dlp)
2. List latest N videos (scrapetube)
3. Download thumbnail images (requests → YouTube CDN)
4. Get transcripts (youtube-transcript-api)
"""

import os
import re
import requests
import scrapetube
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from backend.config import THUMBNAILS_DIR


def resolve_channel_id(url: str) -> str:
    """
    Convert any YouTube channel URL format to a channel ID.
    Handles: @handle, /c/name, /channel/UCxxx, full URLs, or raw channel IDs.
    """
    url = url.strip()

    # Already a channel ID
    if re.match(r"^UC[\w-]{22}$", url):
        return url

    # Make sure it's a full URL
    if not url.startswith("http"):
        if url.startswith("@"):
            url = f"https://www.youtube.com/{url}"
        else:
            url = f"https://www.youtube.com/{url}"

    # Ensure it points to the videos tab for reliable extraction
    if "/videos" not in url:
        url = url.rstrip("/") + "/videos"

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "playlist_items": "1",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        channel_id = info.get("channel_id")
        if channel_id:
            return channel_id
        # Fallback: try the uploader_id or id
        uploader_id = info.get("uploader_id", "")
        if uploader_id.startswith("UC"):
            return uploader_id
        # Last resort: check entries
        entries = info.get("entries", [])
        if entries:
            first = next(iter(entries), None)
            if first and first.get("channel_id"):
                return first["channel_id"]
    raise ValueError(f"Could not resolve channel ID from: {url}")


def get_latest_videos(channel_id: str, limit: int = 10) -> list[dict]:
    """
    Get the latest N videos from a channel using scrapetube.
    Returns list of dicts with: id, title, view_count, published.
    """
    videos = []
    for video in scrapetube.get_channel(channel_id):
        title_runs = video.get("title", {}).get("runs", [])
        title = title_runs[0]["text"] if title_runs else video.get("videoId", "Unknown")

        view_text = video.get("viewCountText", {}).get("simpleText", "0 views")

        published = video.get("publishedTimeText", {}).get("simpleText", "")

        videos.append({
            "id": video["videoId"],
            "title": title,
            "views": view_text,
            "published": published,
        })
        if len(videos) >= limit:
            break

    return videos


def download_thumbnail_with_source(video_id: str, save_dir: str = None) -> tuple[str | None, str | None]:
    """
    Download the highest quality thumbnail for a video.
    Returns the saved file path and actual source URL, or (None, None) if download failed.
    """
    save_dir = save_dir or THUMBNAILS_DIR
    os.makedirs(save_dir, exist_ok=True)

    for quality in ["maxresdefault", "sddefault", "hqdefault"]:
        url = f"https://img.youtube.com/vi/{video_id}/{quality}.jpg"
        try:
            resp = requests.get(url, timeout=10)
            # YouTube returns 200 with a tiny placeholder if maxres doesn't exist
            if resp.status_code == 200 and len(resp.content) > 2000:
                path = os.path.join(save_dir, f"{video_id}.jpg")
                with open(path, "wb") as f:
                    f.write(resp.content)
                return path, url
        except requests.RequestException:
            continue

    return None, None


def download_thumbnail(video_id: str, save_dir: str = None) -> str | None:
    """
    Download the highest quality thumbnail for a video.
    Returns the saved file path, or None if download failed.
    """
    path, _ = download_thumbnail_with_source(video_id, save_dir)
    return path


def get_transcript(video_id: str) -> str | None:
    """
    Get the transcript/captions for a video.
    Returns the full text as a string, or None if unavailable.
    Uses the new instance-based YouTubeTranscriptApi (v1.x).
    """
    api = YouTubeTranscriptApi()
    try:
        transcript = api.fetch(video_id, languages=["en"])
        full_text = " ".join([snippet.text for snippet in transcript])
        return full_text
    except Exception:
        # Try listing available transcripts and pick any
        try:
            transcript_list = api.list(video_id)
            for t in transcript_list:
                if "en" in t.language_code:
                    fetched = t.fetch()
                    return " ".join([snippet.text for snippet in fetched])
            # Try first available and translate
            for t in transcript_list:
                try:
                    fetched = t.translate("en").fetch()
                    return " ".join([snippet.text for snippet in fetched])
                except Exception:
                    continue
        except Exception:
            pass
    return None


def get_channel_metadata(channel_id: str) -> dict:
    """Get channel name and profile picture using yt-dlp."""
    url = f"https://www.youtube.com/channel/{channel_id}"
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "playlist_items": "0"}) as ydl:
            info = ydl.extract_info(url, download=False)
            name = info.get("channel") or info.get("uploader") or info.get("title") or ""
            # Channel avatar/profile pic
            thumbnails = info.get("thumbnails", [])
            avatar_url = None
            for t in thumbnails:
                if "avatar" in t.get("id", "") or "avatar" in t.get("url", ""):
                    avatar_url = t["url"]
                    break
            if not avatar_url and thumbnails:
                avatar_url = thumbnails[0].get("url")
            return {"name": name, "avatar_url": avatar_url}
    except Exception:
        return {"name": "", "avatar_url": None}


def scrape_channel(url: str, limit: int = 10) -> dict:
    """
    Full scraping pipeline.
    Takes a channel URL, returns all scraped data ready for analysis.
    """
    print(f"[1/5] Resolving channel URL: {url}")
    channel_id = resolve_channel_id(url)
    print(f"       Channel ID: {channel_id}")

    print(f"[2/5] Getting channel metadata...")
    meta = get_channel_metadata(channel_id)
    channel_name = meta.get("name", "")
    print(f"       Channel name: {channel_name}")

    print(f"[3/5] Fetching latest {limit} videos...")
    videos = get_latest_videos(channel_id, limit=limit)
    print(f"       Found {len(videos)} videos")

    print(f"[4/5] Downloading thumbnails...")
    for video in videos:
        thumb_path, thumb_source_url = download_thumbnail_with_source(video["id"])
        video["thumbnail_path"] = thumb_path
        video["thumbnail_source_url"] = thumb_source_url
        status = "OK" if thumb_path else "SKIP"
        print(f"       [{status}] {video['title'][:50]}")

    print(f"[5/5] Fetching transcripts...")
    for video in videos:
        transcript = get_transcript(video["id"])
        video["transcript"] = transcript
        status = "OK" if transcript else "SKIP"
        print(f"       [{status}] {video['title'][:50]}")

    # Summary
    thumbs_ok = sum(1 for v in videos if v.get("thumbnail_path"))
    trans_ok = sum(1 for v in videos if v.get("transcript"))
    print(f"\nDone! {thumbs_ok}/{len(videos)} thumbnails, {trans_ok}/{len(videos)} transcripts")

    return {
        "channel_id": channel_id,
        "channel_url": url,
        "channel_name": channel_name,
        "avatar_url": meta.get("avatar_url"),
        "videos": videos,
    }
