import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterator

from appdb import AppDb, get_artist_key
from artwork import find_artwork
from fetch import Song, fetch_songs
from model_download import (begin_download, download_model, fail_download,
                            finish_download, get_download_size,
                            is_model_downloaded, update_download)

# Songs and queries are over-provisioned by this factor, since the model rejects some songs.
CANDIDATES_PER_RECOMMENDATION = 2
# New queries are generated after a round that did not reach the requested count, up to this many rounds.
MAX_ROUNDS = 3
# A round searches its queries this many times, each time asking for twice as many songs per query.
SEARCH_PASSES = 3
# A lead artist with this many songs among the last WINDOW recommended is avoided: queries steer away, their songs go last.
FREQUENT_ARTIST_RECOMMENDATIONS = 3
FREQUENT_ARTIST_WINDOW = 100
NO_TASTE_MESSAGE = "Set your taste first"

# (query, tier) as generated from the taste.
Search = tuple[str, str]
# (song, query that found it, tier of that query).
FoundSong = tuple[Song, str, str]


def _is_blocked(artist: str, blocked_artists: frozenset[str] | set[str]) -> bool:
    # Any credited artist counts, so a disliked guest blocks "Lead, Guest"; the whole credit covers names with a comma.
    credits = {artist.strip().casefold(), *(name.strip().casefold() for name in artist.split(","))}
    return not credits.isdisjoint(blocked_artists)


def _find_songs(
    searches: list[Search],
    count: int,
    skip_ids: set[str],
    workdir: Path,
    avoid_artists: frozenset[str] | set[str] = frozenset(),
    blocked_artists: frozenset[str] | set[str] = frozenset(),
    seen_artists: set[str] | None = None,
) -> Iterator[FoundSong]:
    """Yield songs found by `searches`, at most one per artist, looking deeper in each of SEARCH_PASSES passes.

    Each pass asks the queries for twice as many songs in total as the last, starting at `count`.
    Songs by `avoid_artists` (artist keys) come last; songs crediting `blocked_artists` (casefolded names) are dropped.
    `seen_artists` holds artists already used, so pass the same set to every round of a run.
    """
    target = count
    if seen_artists is None:
        seen_artists = set()
    deferred: list[FoundSong] = []

    for _ in range(SEARCH_PASSES):
        remaining = target
        for i, (query, tier) in enumerate(searches):
            if remaining == 0:
                break
            # Each query takes an equal share of what is still missing, so a query that finds less is made up by later ones.
            share = math.ceil(remaining / (len(searches) - i))
            for song in fetch_songs(query, share, skip_ids, workdir):
                # Later queries and passes must not return this song again.
                skip_ids.add(song.video_id)

                if _is_blocked(song.artist, blocked_artists):
                    song.clip_path.unlink(missing_ok=True)
                    continue

                # Skip songs by artists already seen anywhere in this run.
                artist_key = get_artist_key(song.artist)
                if artist_key in seen_artists:
                    song.clip_path.unlink(missing_ok=True)
                    continue
                seen_artists.add(artist_key)

                # Held back songs do not count toward this pass's share.
                if artist_key in avoid_artists:
                    deferred.append((song, query, tier))
                    continue
                remaining -= 1
                yield song, query, tier
        target *= 2
    yield from deferred


def download_missing_models(model_ids: list[str]) -> Iterator[dict]:
    """Download the uncached models one after another, yielding nothing when all are cached.

    One downloading_models event lists every missing model with its size first. Each download is then bracketed by
    downloading_model and model_downloaded events, with download_progress events between them.

    Progress is also kept in the shared download registry, so clients that did not start the download can show it.
    """
    missing = [model_id for model_id in model_ids if not is_model_downloaded(model_id)]
    current: str | None = None
    try:
        if not missing:
            return

        sizes = {model_id: get_download_size(model_id) for model_id in missing}
        for model_id in missing:
            begin_download(model_id, sizes[model_id])
        yield {"type": "downloading_models", "models": [{"model": m, "total_bytes": sizes[m]} for m in missing]}
        for model_id in missing:
            current = model_id
            update_download(model_id)
            yield {"type": "downloading_model", "model": model_id, "total_bytes": sizes[model_id]}
            for event in download_model(model_id, sizes[model_id]):
                update_download(
                    model_id,
                    downloaded_bytes=event["downloaded_bytes"],
                    total_bytes=event["total_bytes"],
                    bytes_per_second=event["bytes_per_second"],
                    seconds_remaining=event["seconds_remaining"],
                )
                yield event
            finish_download(model_id)
            yield {"type": "model_downloaded", "model": model_id}
    except Exception as e:
        # Before the first download starts, every missing model is affected.
        for model_id in [current] if current else missing:
            fail_download(model_id, str(e))
        raise
    finally:
        # Includes cached models, whose "pending" entry may have been set by a queued Models-page download.
        for model_id in model_ids:
            finish_download(model_id)


def run(profile_id: int, count: int, exploration: int, appdb: AppDb) -> Iterator[dict]:
    """Find and analyze new songs for a profile until `count` are recommended, yielding a progress event dict per step.

    Search queries are generated from the taste at the given `exploration` level (0-100). A round that falls short
    of `count` is followed by a round of new queries, up to MAX_ROUNDS.
    Events, in order: started, [warning], [downloading_*], then per round queries, fetching and analyzing/scored per song
    (with a warning after the first analyzing when the audio model lands on the CPU), and done.
    """
    # Heavy imports are deferred so server startup stays fast.
    from analyze import analyze
    from inference import get_audio_placement_warning, get_hardware_warning
    from model_registry import get_model_spec
    from queries import generate_queries

    # 1. Load the current taste and the ids that must not be recommended again.
    saved_taste = appdb.get_current_taste(profile_id)
    if saved_taste is None:
        raise RuntimeError(NO_TASTE_MESSAGE)
    taste = saved_taste.text
    skip_ids = appdb.get_seen_ids(profile_id)
    # Artists recommended often already are avoided so the results stay varied.
    artist_counts = appdb.get_recommended_artist_counts(profile_id, FREQUENT_ARTIST_WINDOW)
    frequent_artists = [artist for artist, n in artist_counts.items() if n >= FREQUENT_ARTIST_RECOMMENDATIONS]
    yield {"type": "started", "count": count, "exploration": exploration}

    # 2. Warn up front when this computer will run the models on the CPU.
    hardware_warning = get_hardware_warning()
    if hardware_warning:
        yield {"type": "warning", "code": "cpu_only", "message": hardware_warning}

    # 3. Download every model this run needs now, so no later step stalls on a download.
    yield from download_missing_models([get_model_spec("query").id, get_model_spec("analysis").id])

    analyzed = 0
    recommended = 0
    candidate_limit = count * CANDIDATES_PER_RECOMMENDATION
    avoid_keys = {get_artist_key(artist) for artist in frequent_artists}
    blocked_keys = {artist.strip().casefold() for artist in saved_taste.profile.disliked_artists}
    # Shared across rounds so a later round never repeats a query or an artist.
    used_queries: dict[str, str] = {}
    seen_artists: set[str] = set()
    is_placement_checked = False
    
    # Songs downloaded into the temporary directory are automatically cleaned up after analysis.
    with tempfile.TemporaryDirectory(prefix="music-recs-") as workdir:
        for _ in range(MAX_ROUNDS):
            # 4. Generate the search queries, one per candidate song at most, split across tiers by `exploration`.
            generated = generate_queries(
                taste,
                saved_taste.profile.liked_artists,
                exploration,
                candidate_limit,
                [*frequent_artists, *used_queries.values()],
            )
            searches = [(g.query, g.tier) for g in generated if g.query.casefold() not in used_queries]
            if not searches:
                break
            used_queries.update({query.casefold(): query for query, _ in searches})
            yield {"type": "queries", "queries": [{"query": q, "tier": tier} for q, tier in searches]}

            # 5. Download clips for each query and analyze them one at a time, stopping once enough are recommended.
            yield {"type": "fetching"}
            with ThreadPoolExecutor(max_workers=1) as pool:
                songs = _find_songs(
                    searches, candidate_limit, skip_ids, Path(workdir), avoid_keys, blocked_keys, seen_artists
                )
                # fetch_songs downloads several clips ahead in parallel; this thread only hands them to the analyzer.
                pending = pool.submit(next, songs, None)
                try:
                    while (found := pending.result()) is not None:
                        song, song_query, tier = found
                        # Start fetching the next song while this one is analyzed.
                        pending = pool.submit(next, songs, None)
                        analyzed += 1

                        # Looked up before analysis so the loading card shows the same art as the final card.
                        artwork = find_artwork(song.video_id, song.artist, song.title, song.album, song.lead_artist)
                        result = {
                            "video_id": song.video_id,
                            "title": song.title,
                            "artist": song.artist,
                            "url": song.url,
                            "query": song_query,
                            "tier": tier,
                            "thumbnail_url": artwork.thumbnail_url,
                            "album_art_url": artwork.album_art_url,
                            "album": artwork.album,
                        }
                        yield {"type": "analyzing", "index": analyzed, "recommended_count": recommended, **result}

                        # Only a loaded model knows its placement; a GPU too small for it falls back to the CPU.
                        if not is_placement_checked:
                            is_placement_checked = True
                            placement_warning = get_audio_placement_warning()
                            if placement_warning and placement_warning != hardware_warning:
                                yield {"type": "warning", "code": "cpu_only", "message": placement_warning}

                        # 6. Ask the audio model for a verdict; the clip is no longer needed after.
                        verdict = analyze(song.clip_path, taste, exploration)
                        song.clip_path.unlink(missing_ok=True)

                        # 7. Cache the song so later runs skip it, then report.
                        appdb.add_song(
                            profile_id,
                            song.video_id,
                            song.title,
                            song.artist,
                            song.url,
                            verdict.recommended,
                            verdict.confidence,
                            song_query,
                            thumbnail_url=artwork.thumbnail_url,
                            album_art_url=artwork.album_art_url,
                            album=artwork.album,
                            musicbrainz_recording_id=artwork.recording_id,
                            musicbrainz_release_group_id=artwork.release_group_id,
                        )

                        recommended += verdict.recommended
                        yield {
                            "type": "scored",
                            "index": analyzed,
                            **result,
                            "recommended": verdict.recommended,
                            "confidence": verdict.confidence,
                            "musicbrainz_recording_id": artwork.recording_id,
                            "musicbrainz_release_group_id": artwork.release_group_id,
                        }
                        if recommended >= count:
                            break
                finally:
                    # Let the in-flight pull finish, then stop downloads before the workdir is deleted.
                    pool.shutdown(wait=True)
                    songs.close()
            if recommended >= count:
                break

    yield {"type": "done", "analyzed": analyzed, "recommended": recommended, "count": count}
