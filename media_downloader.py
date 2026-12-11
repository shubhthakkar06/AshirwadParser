import os
import re
import glob
import shutil
import tempfile


def get_ffmpeg_path():
    for candidate in (
        shutil.which("ffmpeg"),
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg",
    ):
        if candidate and os.path.exists(candidate):
            bin_dir = os.path.dirname(candidate)
            if bin_dir not in os.environ.get("PATH", ""):
                os.environ["PATH"] = f"{bin_dir}:{os.environ.get('PATH', '')}"
            return candidate
    return None


# Ensure ffmpeg is on PATH before yt_dlp initializes any internal executable caches
get_ffmpeg_path()

import yt_dlp


class DownloadError(Exception):
    """User-friendly download/trim error."""


def sanitize_filename(name, max_len=80):
    cleaned = re.sub(r'[\\/*?:"<>|]+', "", name or "ashirwad")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._-")
    if not cleaned:
        cleaned = "ashirwad"
    return cleaned[:max_len].strip()


def format_mmss(total_seconds):
    total_seconds = max(0, int(total_seconds))
    mins, secs = divmod(total_seconds, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _prepare_cookie_file(tmp_dir, cookie_text=None):
    env_cookie_path = os.getenv("YOUTUBE_COOKIES_FILE", "cookies.txt")
    if env_cookie_path and os.path.exists(env_cookie_path):
        return env_cookie_path
    raw = (cookie_text or os.getenv("YOUTUBE_COOKIES", "") or "").strip()
    if raw:
        cookie_path = os.path.join(tmp_dir, "cookies.txt")
        with open(cookie_path, "w", encoding="utf-8") as f:
            f.write(raw + "\n")
        return cookie_path
    return None


def fetch_video_info(url, cookie_text=None):
    """Fetch basic metadata (title, duration) without downloading media."""
    ffmpeg_path = get_ffmpeg_path()
    with tempfile.TemporaryDirectory() as tmp_dir:
        cookie_file = _prepare_cookie_file(tmp_dir, cookie_text)
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "js_runtimes": {"deno": {}, "node": {}},
            "remote_components": ["ejs:github"],
        }
        if ffmpeg_path:
            opts["ffmpeg_location"] = ffmpeg_path
        if cookie_file:
            opts["cookiefile"] = cookie_file
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return {
                    "title": info.get("title") or "Guruhari Ashirwad",
                    "duration": int(info.get("duration") or 0),
                }
        except Exception as e:
            msg = str(e)
            if "not a bot" in msg.lower() or "sign in" in msg.lower():
                raise DownloadError(
                    "YouTube asked for bot verification on this server IP. "
                    "Add `YOUTUBE_COOKIES` in Streamlit Secrets for cloud downloads, or run locally."
                ) from e
            raise DownloadError(f"Could not inspect video: {msg}") from e


def download_and_trim_ashirwad(
    url,
    title="Guruhari_Ashirwad",
    media_format="MP3",
    trim_enabled=False,
    start_sec=0,
    end_sec=0,
    cookie_text=None,
):
    """
    Download an Ashirwad video or audio from YouTube, optionally trimming [start_sec, end_sec].
    Returns (file_bytes, download_filename, mime_type).
    """
    ffmpeg_path = get_ffmpeg_path()
    if not ffmpeg_path:
        raise DownloadError(
            "FFmpeg is not installed in this environment. "
            "Make sure `packages.txt` contains `ffmpeg` (cloud) or install ffmpeg locally."
        )

    fmt_upper = media_format.upper().strip()
    if fmt_upper not in ("MP3", "MP4"):
        raise DownloadError(f"Unsupported format: {media_format}")

    if trim_enabled:
        start_sec = int(start_sec)
        end_sec = int(end_sec)
        if start_sec < 0 or end_sec <= start_sec:
            raise DownloadError(
                "Invalid trim range: End time must be greater than Start time."
            )

    safe_title = sanitize_filename(title)
    time_tag = f"_{format_mmss(start_sec).replace(':', '-')}_to_{format_mmss(end_sec).replace(':', '-')}" if trim_enabled else ""
    ext = "mp3" if fmt_upper == "MP3" else "mp4"
    mime_type = "audio/mpeg" if fmt_upper == "MP3" else "video/mp4"
    download_filename = f"{safe_title}{time_tag}.{ext}"

    with tempfile.TemporaryDirectory() as tmp_dir:
        cookie_file = _prepare_cookie_file(tmp_dir, cookie_text)
        out_template = os.path.join(tmp_dir, "output.%(ext)s")

        base_opts = {
            "outtmpl": out_template,
            "ffmpeg_location": ffmpeg_path,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "js_runtimes": {"deno": {}, "node": {}},
            "remote_components": ["ejs:github"],
        }
        if cookie_file:
            base_opts["cookiefile"] = cookie_file

        if trim_enabled:
            base_opts["download_ranges"] = yt_dlp.utils.download_range_func(
                None, [(start_sec, end_sec)]
            )
            base_opts["force_keyframes_at_cuts"] = True

        if fmt_upper == "MP3":
            primary_fmt = "bestaudio/best"
            fallback_fmt = "bestaudio/best[ext=mp4]/best"
            base_opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
        else:
            primary_fmt = (
                "bestvideo[vcodec^=avc][height<=720]+bestaudio[acodec^=mp4a]/"
                "bestvideo[height<=720]+bestaudio/best[ext=mp4][height<=720]/best[ext=mp4]/best"
            )
            fallback_fmt = "best[ext=mp4]/best"
            base_opts["merge_output_format"] = "mp4"

        attempts = [
            {**base_opts, "format": primary_fmt},
            {
                **base_opts,
                "format": fallback_fmt,
                "extractor_args": {
                    "youtube": {"player_client": ["android_vr", "tv", "web_safari"]}
                },
            },
            {**base_opts, "format": "bestaudio/best" if fmt_upper == "MP3" else "best"},
        ]

        errors = []
        for opts in attempts:
            try:
                # Clean partial files between attempts
                for old_f in glob.glob(os.path.join(tmp_dir, "output*")):
                    try:
                        os.remove(old_f)
                    except OSError:
                        pass
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([url])
                target_file = os.path.join(tmp_dir, f"output.{ext}")
                if not os.path.exists(target_file):
                    candidates = [
                        p
                        for p in glob.glob(os.path.join(tmp_dir, "output*"))
                        if p.endswith(f".{ext}")
                    ]
                    if candidates:
                        target_file = candidates[0]
                if os.path.exists(target_file) and os.path.getsize(target_file) > 0:
                    with open(target_file, "rb") as f:
                        return f.read(), download_filename, mime_type
            except Exception as e:
                errors.append(str(e))

        combined_err = " | ".join(errors) if errors else "Unknown download failure"
        if any(tok in combined_err.lower() for tok in ("not a bot", "sign in", "cookies")):
            raise DownloadError(
                "YouTube blocked this cloud server IP with a bot check ('Sign in to confirm you're not a bot'). "
                "To make downloads work from Streamlit Cloud, add `YOUTUBE_COOKIES` to Streamlit Secrets — "
                "or run the web app locally (`streamlit run app.py`) where downloads work directly."
            )
        raise DownloadError(f"Failed to download/trim media: {errors[0] if errors else combined_err}")
