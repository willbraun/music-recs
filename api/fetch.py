import logging
import re
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from urllib.parse import quote_plus

import truststore
import yt_dlp
from paths import get_ffmpeg_path
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor
from yt_dlp.utils import YoutubeDLError

CLIP_SECONDS = 45
MIN_DURATION = 90
MAX_DURATION = 480
MIN_VIEWS = 1000
OVERFETCH = 3
# Single-threaded to avoid being flagged by YouTube for excessive requests
DOWNLOAD_WORKERS = 1
DOWNLOAD_ATTEMPTS = 3
SOCKET_TIMEOUT = 20
# Bounds one candidate across all its attempts; the stream stalls that SOCKET_TIMEOUT misses end here.
DOWNLOAD_TIMEOUT = 120
# This many candidates failing in a row means YouTube is refusing us, not that those videos are bad.
MAX_CONSECUTIVE_FAILURES = 3

logger = logging.getLogger(__name__)

# Verify TLS against the OS certificate store; Windows machines often lack the roots Python's bundle expects.
truststore.inject_into_ssl()


class FetchError(Exception):
    """Fetching songs failed in a way retrying other candidates will not fix."""

NON_STUDIO = re.compile(
    r"\b(live|remix(es)?|rmx|cover|acoustic|karaoke|instrumental|sped up|slowed|reverb|mix|session|"
    r"version|podcast|mashup|nightcore|8d)\b",
    re.IGNORECASE,
)

AI_GENERATED = re.compile(
    r"\b(suno|udio|(ai|artificial intelligence)[- ](generated|made|music|created|vocals?|voice)|"
    r"(generated|made|created|composed|produced) (with|by|using) (ai|suno|udio))\b",
    re.IGNORECASE,
)


@dataclass
class Song:
    video_id: str
    title: str
    artist: str
    url: str
    clip_path: Path
    album: str | None = None
    lead_artist: str | None = None


def _get_qualifiers(title: str) -> str:
    # Only brackets and dash suffixes, so titles like "Live Forever" survive.
    return " ".join(re.findall(r"[(\[]([^)\]]*)[)\]]", title) + title.split(" - ")[1:])


def _is_studio(info: dict) -> bool:
    title = info.get("track") or ""
    artist = info.get("artist") or ""
    if not title or not artist:
        return False
    if not MIN_DURATION <= (info.get("duration") or 0) <= MAX_DURATION:
        return False
    if (info.get("view_count") or 0) < MIN_VIEWS:
        return False
    tags = info.get("tags") or []
    metadata = " ".join([info.get("title") or "", info.get("description") or "", info.get("uploader") or "", *tags])
    if AI_GENERATED.search(metadata) or any(tag.strip().casefold() == "ai" for tag in tags):
        return False
    return not (
        NON_STUDIO.search(_get_qualifiers(info.get("title") or ""))
        or NON_STUDIO.search(_get_qualifiers(title))
        or NON_STUDIO.search(info.get("album") or "")
    )


def _search(query: str, limit: int) -> list[dict]:
    url = f"https://music.youtube.com/search?q={quote_plus(query)}#songs"
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "playlistend": limit,
        "socket_timeout": SOCKET_TIMEOUT,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except YoutubeDLError as e:
        raise FetchError(f"Searching YouTube Music failed: {e}") from e
    # Flat entries only carry id/title/url, so title is the only pre-fetch filter.
    return [
        e
        for e in info["entries"]
        if not NON_STUDIO.search(_get_qualifiers(e.get("title") or ""))
        and not AI_GENERATED.search(e.get("title") or "")
    ]


def _select_middle_clip(info: dict, _ydl) -> list[dict]:
    start = max(0, (info["duration"] - CLIP_SECONDS) / 2)
    return [{"start_time": start, "end_time": start + CLIP_SECONDS}]


class _SilentLogger:
    # Download errors are retried and reported by _download_song, so yt-dlp's own output is noise.
    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


def _download_song(video_id: str, workdir: Path) -> Song | None:
    """Fetch metadata and, for studio songs, download the clip; None if rejected, FetchError if it failed."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": SOCKET_TIMEOUT,
        # ffmpeg downloads the clip and has no timeout of its own; this is its read/write timeout in microseconds.
        "external_downloader_args": {"ffmpeg_i": ["-rw_timeout", str(SOCKET_TIMEOUT * 1_000_000)]},
        "format": "bestaudio/best",
        "outtmpl": str(workdir / "%(id)s.%(ext)s"),
        "download_ranges": _select_middle_clip,
        "force_keyframes_at_cuts": True,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
    }
    ffmpeg_path = get_ffmpeg_path()
    if ffmpeg_path:
        opts["ffmpeg_location"] = ffmpeg_path
        # yt-dlp's downloader choice ignores the ffmpeg_location option and looks on PATH, which a Finder-launched app lacks.
        # The setting is per-thread, so it is set here rather than at startup.
        FFmpegPostProcessor._ffmpeg_location.set(ffmpeg_path)
    url = f"https://www.youtube.com/watch?v={video_id}"
    for attempt in range(DOWNLOAD_ATTEMPTS):
        try:
            # YoutubeDL instances aren't thread-safe, so each task gets its own.
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not _is_studio(info):
                    return None
                ydl.process_ie_result(info, download=True)
            break
        except YoutubeDLError as e:
            logger.warning("Attempt %d/%d for %s failed: %s", attempt + 1, DOWNLOAD_ATTEMPTS, video_id, e)
            # An age-gate sign-in belongs to the video, so retrying cannot help and the video is just skipped.
            if "Please sign in" in str(e):
                return None
            # ffmpeg fails sporadically (HTTP errors on the stream URL); a fresh extraction usually fixes it.
            if attempt == DOWNLOAD_ATTEMPTS - 1:
                raise FetchError(str(e)) from e
    # yt-dlp joins `artists` with ", " into `artist`, so names containing commas survive only in the list.
    lead_artist = (info.get("artists") or [info["artist"]])[0]
    return Song(info["id"], info["track"], info["artist"], url, workdir / f"{info['id']}.wav", info.get("album") or None, lead_artist)


def fetch_songs(
    query: str, count: int, skip_ids: set[str], workdir: Path
) -> Iterator[Song]:
    """Yield up to `count` studio-song audio clips; record considered ids in `skip_ids`.

    Up to DOWNLOAD_WORKERS candidates are fetched ahead of the consumer, in search order.
    Raises FetchError when MAX_CONSECUTIVE_FAILURES candidates fail in a row or one exceeds DOWNLOAD_TIMEOUT.
    """
    # Search can list a video twice; parallel downloads of one id would clobber each other's .part file.
    unique_ids = dict.fromkeys(e["id"] for e in _search(query, count * OVERFETCH))
    candidates = iter([video_id for video_id in unique_ids if video_id not in skip_ids])
    pending: deque[Future[Song | None]] = deque()
    yielded = 0
    failures = 0
    pool = ThreadPoolExecutor(max_workers=DOWNLOAD_WORKERS)
    # A timed-out download cannot be interrupted, so waiting for it on exit would hang again.
    timed_out = False
    try:
        while yielded < count:
            while len(pending) < DOWNLOAD_WORKERS and (video_id := next(candidates, None)):
                skip_ids.add(video_id)
                pending.append(pool.submit(_download_song, video_id, workdir))
            if not pending:
                return
            try:
                song = pending.popleft().result(timeout=DOWNLOAD_TIMEOUT)
            except FutureTimeoutError:
                timed_out = True
                logger.error("A download made no progress for %d seconds", DOWNLOAD_TIMEOUT)
                raise FetchError(f"Downloading from YouTube timed out after {DOWNLOAD_TIMEOUT} seconds") from None
            except FetchError as e:
                failures += 1
                if failures >= MAX_CONSECUTIVE_FAILURES:
                    raise FetchError(f"Downloading from YouTube failed {failures} times in a row: {e}") from e
                continue
            failures = 0
            if song is None:
                continue
            yielded += 1
            yield song
    finally:
        for future in pending:
            future.cancel()
        pool.shutdown(wait=not timed_out)
