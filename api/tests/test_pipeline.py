from pathlib import Path
from types import SimpleNamespace

import pipeline
import pytest
from analyze import Verdict
from appdb import AppDb
from artwork import SongArtwork
from fetch import Song
from huggingface_hub.errors import LocalEntryNotFoundError
from model_download import begin_download, get_download
from taste_profile import TasteProfile

PROFILE_ID = 1


def _song(video_id: str, tmp_path: Path, artist: str | None = None) -> Song:
    clip = tmp_path / f"{video_id}.wav"
    clip.touch()
    return Song(video_id, f"Title {video_id}", artist or f"Artist {video_id}", f"https://example.com/{video_id}", clip, f"YouTube album {video_id}", f"Lead {video_id}")


def test_find_songs_distributes_requests_across_queries(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    requested: list[tuple[str, int]] = []

    def fake_fetch(query: str, count: int, skip_ids: set[str], workdir: Path):
        requested.append((query, count))
        for i in range(count):
            yield _song(f"{query}{i}", tmp_path)

    monkeypatch.setattr(pipeline, "fetch_songs", fake_fetch)
    songs = pipeline._find_songs([("a", "familiar"), ("b", None)], 5, set(), tmp_path)

    first_batch = [next(songs) for _ in range(5)]

    assert requested == [("a", 3), ("b", 2)]
    assert [(song.video_id, query, tier) for song, query, tier in first_batch] == [
        ("a0", "a", "familiar"),
        ("a1", "a", "familiar"),
        ("a2", "a", "familiar"),
        ("b0", "b", None),
        ("b1", "b", None),
    ]


def test_find_songs_doubles_the_request_in_each_pass(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    counts: list[int] = []

    def fake_fetch(query: str, count: int, skip_ids: set[str], workdir: Path):
        counts.append(count)
        return iter(())

    monkeypatch.setattr(pipeline, "fetch_songs", fake_fetch)

    assert list(pipeline._find_songs([("a", None)], 1, set(), tmp_path)) == []
    assert counts == [1, 2, 4]


def test_find_songs_skips_artists_seen_in_an_earlier_round(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fetched = [_song("a", tmp_path, "Flume"), _song("b", tmp_path, "Muse")]
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter(fetched))
    seen_artists = {"flume"}

    found = list(pipeline._find_songs([("a", None)], 2, set(), tmp_path, seen_artists=seen_artists))

    assert [song.video_id for song, _, _ in found] == ["b"]
    assert seen_artists == {"flume", "muse"}


def test_find_songs_skips_repeat_artists_and_deletes_their_clips(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fetched = [
        _song("a", tmp_path, "Flume"),
        _song("b", tmp_path, " flume "),
        _song("c", tmp_path, "Tame Impala"),
        _song("d", tmp_path, "Flume, Kai"),
    ]
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter(fetched))

    found = list(pipeline._find_songs([("a", None)], 3, set(), tmp_path))

    assert [song.video_id for song, _, _ in found] == ["a", "c"]
    assert not fetched[1].clip_path.exists()
    assert not fetched[3].clip_path.exists()


def test_find_songs_defers_avoided_artists_to_the_end(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(pipeline, "SEARCH_PASSES", 1)
    fetched = [_song("a", tmp_path, "Flume"), _song("b", tmp_path, "Muse")]
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter(fetched))

    found = list(pipeline._find_songs([("a", None)], 1, set(), tmp_path, {"flume"}))

    assert [song.video_id for song, _, _ in found] == ["b", "a"]
    assert fetched[0].clip_path.exists()


def test_find_songs_holds_avoided_artists_until_every_pass_is_done(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(pipeline, "SEARCH_PASSES", 2)
    passes = iter([[_song("a", tmp_path, "Flume")], [_song("b", tmp_path, "Muse")]])
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter(next(passes)))

    found = list(pipeline._find_songs([("q", None)], 1, set(), tmp_path, {"flume"}))

    assert [song.video_id for song, _, _ in found] == ["b", "a"]


def test_find_songs_never_yields_blocked_artists_and_deletes_their_clips(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fetched = [
        _song("a", tmp_path, "Flume"),
        _song("b", tmp_path, "Muse, FLUME"),
        _song("c", tmp_path, "Tyler, The Creator"),
        _song("d", tmp_path, "Tame Impala"),
    ]
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter(fetched))
    skip_ids: set[str] = set()

    found = list(pipeline._find_songs([("a", None)], 4, skip_ids, tmp_path, blocked_artists={"flume", "tyler, the creator"}))

    assert [song.video_id for song, _, _ in found] == ["d"]
    assert not any(song.clip_path.exists() for song in fetched[:3])
    assert {"a", "b", "c"} <= skip_ids


def test_find_songs_records_yielded_ids_as_skipped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(pipeline, "fetch_songs", lambda *args: iter([_song("x", tmp_path)]))
    skip_ids: set[str] = set()

    list(pipeline._find_songs([("a", None)], 1, skip_ids, tmp_path))

    assert "x" in skip_ids


def test_download_missing_models_skips_cached_models(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []
    monkeypatch.setattr("huggingface_hub.snapshot_download", lambda *args, **kwargs: calls.append((args, kwargs)))

    assert list(pipeline.download_missing_models(["org/a", "org/b"])) == []
    assert calls == [(("org/a",), {"local_files_only": True}), (("org/b",), {"local_files_only": True})]


def _fake_hub(monkeypatch: pytest.MonkeyPatch, cached: set[str], sizes: dict[str, int]) -> list[tuple[str, str]]:
    """Replaces snapshot_download and download_model; returns the (model, action) calls in order."""
    calls: list[tuple[str, str]] = []

    def fake_download(model_id: str, local_files_only: bool = False, dry_run: bool = False, tqdm_class=None):
        if local_files_only:
            calls.append((model_id, "check"))
            if model_id not in cached:
                raise LocalEntryNotFoundError("missing")
            return "path"
        calls.append((model_id, "size"))
        return [SimpleNamespace(file_size=sizes[model_id], will_download=True)]

    def fake_download_model(model_id: str, total_bytes: int | None):
        calls.append((model_id, "download"))
        yield {
            "type": "download_progress",
            "model": model_id,
            "downloaded_bytes": total_bytes,
            "total_bytes": total_bytes,
            "bytes_per_second": 0.0,
            "seconds_remaining": 0.0,
        }

    monkeypatch.setattr("huggingface_hub.snapshot_download", fake_download)
    monkeypatch.setattr(pipeline, "download_model", fake_download_model)
    return calls


def test_download_missing_models_downloads_one_missing_model(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_hub(monkeypatch, set(), {"org/model": 300})

    events = list(pipeline.download_missing_models(["org/model"]))

    assert events[0] == {"type": "downloading_models", "models": [{"model": "org/model", "total_bytes": 300}]}
    assert events[1] == {"type": "downloading_model", "model": "org/model", "total_bytes": 300}
    assert events[-2] == {
        "type": "download_progress",
        "model": "org/model",
        "downloaded_bytes": 300,
        "total_bytes": 300,
        "bytes_per_second": 0.0,
        "seconds_remaining": 0.0,
    }
    assert events[-1] == {"type": "model_downloaded", "model": "org/model"}
    assert calls == [("org/model", "check"), ("org/model", "size"), ("org/model", "download")]


def test_download_missing_models_checks_all_first_then_downloads_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_hub(monkeypatch, {"org/cached"}, {"org/a": 10, "org/b": 20})

    events = list(pipeline.download_missing_models(["org/a", "org/cached", "org/b"]))

    assert events[0] == {
        "type": "downloading_models",
        "models": [{"model": "org/a", "total_bytes": 10}, {"model": "org/b", "total_bytes": 20}],
    }
    assert [(event["type"], event["model"]) for event in events if event["type"] != "download_progress" and event["type"] != "downloading_models"] == [
        ("downloading_model", "org/a"),
        ("model_downloaded", "org/a"),
        ("downloading_model", "org/b"),
        ("model_downloaded", "org/b"),
    ]
    assert calls == [
        ("org/a", "check"),
        ("org/cached", "check"),
        ("org/b", "check"),
        ("org/a", "size"),
        ("org/b", "size"),
        ("org/a", "download"),
        ("org/b", "download"),
    ]


def test_download_missing_models_shares_progress_through_the_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_hub(monkeypatch, set(), {"org/a": 10, "org/b": 20})
    seen: dict[str, dict | None] = {}

    for event in pipeline.download_missing_models(["org/a", "org/b"]):
        if event["type"] == "downloading_models":
            seen["queued"] = get_download("org/b")
        elif event["type"] == "downloading_model" and event["model"] == "org/b":
            seen["a_after"] = get_download("org/a")
            seen["b_started"] = get_download("org/b")
        elif event["type"] == "download_progress" and event["model"] == "org/b":
            seen["b_progress"] = get_download("org/b")

    assert seen["queued"] is not None and seen["queued"]["state"] == "pending"
    assert seen["queued"]["total_bytes"] == 20
    assert seen["a_after"] is None
    assert seen["b_started"] is not None and seen["b_started"]["state"] == "downloading"
    assert seen["b_progress"] is not None and seen["b_progress"]["downloaded_bytes"] == 20
    assert get_download("org/b") is None


def test_download_missing_models_records_a_failure_for_the_model_that_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_download(model_id: str, local_files_only: bool = False, dry_run: bool = False, tqdm_class=None):
        if local_files_only:
            raise LocalEntryNotFoundError("missing")
        return [SimpleNamespace(file_size=10, will_download=True)]

    def fake_download_model(model_id: str, total_bytes: int | None):
        if model_id == "org/b":
            raise RuntimeError("network down")
        return iter(())

    monkeypatch.setattr("huggingface_hub.snapshot_download", fake_download)
    monkeypatch.setattr(pipeline, "download_model", fake_download_model)

    with pytest.raises(RuntimeError, match="network down"):
        list(pipeline.download_missing_models(["org/a", "org/b", "org/c"]))

    failed = get_download("org/b")
    assert failed is not None and (failed["state"], failed["error"]) == ("failed", "network down")
    assert get_download("org/a") is None
    assert get_download("org/c") is None


def test_download_missing_models_records_a_failure_for_every_model_when_sizes_are_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_download(model_id: str, local_files_only: bool = False, dry_run: bool = False, tqdm_class=None):
        if local_files_only:
            raise LocalEntryNotFoundError("missing")
        raise OSError("offline")

    monkeypatch.setattr("huggingface_hub.snapshot_download", fake_download)

    with pytest.raises(OSError):
        list(pipeline.download_missing_models(["org/a", "org/b"]))

    assert [(get_download(model_id) or {}).get("state") for model_id in ("org/a", "org/b")] == ["failed", "failed"]


def test_download_missing_models_clears_a_pending_entry_for_an_already_cached_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("huggingface_hub.snapshot_download", lambda *args, **kwargs: "path")
    begin_download("org/a", None)

    assert list(pipeline.download_missing_models(["org/a"])) == []
    assert get_download("org/a") is None


@pytest.fixture
def appdb(tmp_path: Path) -> AppDb:
    db = AppDb(tmp_path / "app.db")
    db.save_taste(PROFILE_ID, TasteProfile(liked_genres=["Rock"], liked_artists=["Flume"]))
    return db


@pytest.fixture
def stub_pipeline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Replaces the model and network layers; verdicts are taken per video id."""
    state = SimpleNamespace(
        found=["a", "b", "c"],
        found_by_round=[],
        verdicts={},
        analyzed=[],
        fetch_args=None,
        generated=[],
        avoided_by_round=[],
        seen_artists_by_round=[],
        artwork_calls=[],
        artwork_albums=[],
        required_models=[],
    )

    def fake_find_songs(
        searches, count, skip_ids, workdir, avoid_artists=frozenset(), blocked_artists=frozenset(), seen_artists=None
    ):
        state.avoid_artists = avoid_artists
        state.blocked_artists = blocked_artists
        state.seen_artists_by_round.append(seen_artists)
        state.fetch_args = (searches, count, set(skip_ids))
        found = state.found_by_round[len(state.generated) - 1] if state.found_by_round else state.found
        for video_id in found:
            yield _song(video_id, tmp_path), searches[0][0], searches[0][1]

    def fake_analyze(clip_path: Path, taste: str, exploration: int) -> Verdict:
        state.analyzed.append((clip_path.stem, taste, exploration))
        return state.verdicts.get(clip_path.stem, Verdict(True, 0.9))

    def fake_generate(taste: str, liked_artists: list[str], exploration: int, count: int, avoid_artists: list[str]):
        state.generated.append((taste, liked_artists, exploration, count))
        state.avoided = avoid_artists
        state.avoided_by_round.append(list(avoid_artists))
        # Later rounds get distinct queries, as the real generator avoids the ones already used.
        query = "generated" if len(state.generated) == 1 else f"generated{len(state.generated)}"
        return [SimpleNamespace(query=query, tier="adjacent")]

    def fake_find_artwork(
        video_id: str, artist: str, title: str, album: str | None = None, lead_artist: str | None = None
    ) -> SongArtwork:
        state.artwork_calls.append(video_id)
        state.artwork_albums.append((album, lead_artist))
        return SongArtwork(
            f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg", f"art-{video_id}", f"Album {video_id}", f"rec-{video_id}", f"rg-{video_id}"
        )

    monkeypatch.setattr(pipeline, "_find_songs", fake_find_songs)
    monkeypatch.setattr(pipeline, "find_artwork", fake_find_artwork)
    def fake_download_missing_models(model_ids: list[str]):
        state.required_models = model_ids
        return iter(())

    monkeypatch.setattr(pipeline, "download_missing_models", fake_download_missing_models)
    monkeypatch.setattr("analyze.analyze", fake_analyze)
    monkeypatch.setattr("queries.generate_queries", fake_generate)
    monkeypatch.setattr("inference.get_hardware_warning", lambda: None)
    state.placement_checks = 0

    def fake_get_audio_placement_warning() -> str | None:
        state.placement_checks += 1
        return state.placement_warning

    state.placement_warning = None
    monkeypatch.setattr("inference.get_audio_placement_warning", fake_get_audio_placement_warning)
    return state


def test_run_stops_once_count_is_recommended(appdb: AppDb, stub_pipeline) -> None:
    events = list(pipeline.run(PROFILE_ID, 2, 40, appdb))

    assert [event["type"] for event in events] == ["started", "queries", "fetching", "analyzing", "scored", "analyzing", "scored", "done"]
    assert events[0] == {"type": "started", "count": 2, "exploration": 40}
    assert events[-1] == {"type": "done", "analyzed": 2, "recommended": 2, "count": 2}
    assert stub_pipeline.fetch_args[0] == [("generated", "adjacent")]
    assert stub_pipeline.fetch_args[1] == 2 * pipeline.CANDIDATES_PER_RECOMMENDATION
    assert [song["video_id"] for song in appdb.list_songs(PROFILE_ID)] == ["b", "a"]


def test_run_scored_event_includes_verdict_and_confidence(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.verdicts["a"] = Verdict(False, 0.7)
    stub_pipeline.found = ["a"]

    scored = [event for event in pipeline.run(PROFILE_ID, 1, 50, appdb) if event["type"] == "scored"][0]

    assert scored["recommended"] is False
    assert scored["confidence"] == 0.7
    assert scored["video_id"] == "a"
    assert "description" not in scored


def test_run_stores_artwork_and_reports_it_on_scored_events(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.found = ["a"]

    events = list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    analyzing = [event for event in events if event["type"] == "analyzing"][0]
    scored = [event for event in events if event["type"] == "scored"][0]
    assert analyzing["thumbnail_url"] == "https://img.youtube.com/vi/a/hqdefault.jpg"
    assert analyzing["album_art_url"] == "art-a"
    assert analyzing["album"] == "Album a"
    assert (scored["thumbnail_url"], scored["album_art_url"], scored["album"]) == (
        "https://img.youtube.com/vi/a/hqdefault.jpg",
        "art-a",
        "Album a",
    )
    assert (scored["musicbrainz_recording_id"], scored["musicbrainz_release_group_id"]) == ("rec-a", "rg-a")
    stored = appdb.list_songs(PROFILE_ID)[0]
    assert (stored["thumbnail_url"], stored["album_art_url"], stored["album"]) == (
        scored["thumbnail_url"],
        "art-a",
        "Album a",
    )
    assert (stored["musicbrainz_recording_id"], stored["musicbrainz_release_group_id"]) == ("rec-a", "rg-a")


def test_run_looks_up_artwork_for_every_song(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.verdicts["a"] = Verdict(False, 0.7)
    stub_pipeline.found = ["a", "b"]

    scored = {event["video_id"]: event for event in pipeline.run(PROFILE_ID, 1, 50, appdb) if event["type"] == "scored"}

    assert stub_pipeline.artwork_calls == ["a", "b"]
    assert stub_pipeline.artwork_albums == [("YouTube album a", "Lead a"), ("YouTube album b", "Lead b")]
    assert scored["a"]["album_art_url"] == "art-a"
    assert scored["a"]["album"] == "Album a"
    assert appdb.list_songs(PROFILE_ID)[1]["album_art_url"] == "art-a"


def test_run_reports_running_recommended_count(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.verdicts["a"] = Verdict(False, 0.7)

    analyzing = [event for event in pipeline.run(PROFILE_ID, 2, 50, appdb) if event["type"] == "analyzing"]

    assert [(event["index"], event["recommended_count"]) for event in analyzing] == [(1, 0), (2, 0), (3, 1)]


def test_run_stores_not_recommended_songs(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.verdicts["a"] = Verdict(False, 0.7)
    stub_pipeline.found = ["a", "b"]

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    stored = {song["video_id"]: (song["recommended"], song["confidence"]) for song in appdb.list_songs(PROFILE_ID)}
    assert stored == {"a": (False, 0.7), "b": (True, 0.9)}


def test_run_deletes_clips_after_analysis(appdb: AppDb, stub_pipeline, tmp_path: Path) -> None:
    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert not (tmp_path / "a.wav").exists()


def test_run_passes_seen_ids_to_the_search(appdb: AppDb, stub_pipeline) -> None:
    appdb.add_song(PROFILE_ID, "seen", "t", "a", "u", True, 0.9, "q")

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert stub_pipeline.fetch_args[2] == {"seen"}


def test_run_generates_tiered_queries(appdb: AppDb, stub_pipeline) -> None:
    events = list(pipeline.run(PROFILE_ID, 1, 80, appdb))

    queries_event = next(event for event in events if event["type"] == "queries")
    assert queries_event["queries"] == [{"query": "generated", "tier": "adjacent"}]
    taste_text = "I like these genres: Rock. My favorite artists are Flume."
    assert stub_pipeline.generated == [
        (taste_text, ["Flume"], 80, 1 * pipeline.CANDIDATES_PER_RECOMMENDATION)
    ]
    assert stub_pipeline.fetch_args[0] == [("generated", "adjacent")]
    assert next(event for event in events if event["type"] == "scored")["tier"] == "adjacent"


def test_run_warns_about_the_cpu_before_downloading_any_model(appdb: AppDb, stub_pipeline, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("inference.get_hardware_warning", lambda: "No usable GPU")

    events = pipeline.run(PROFILE_ID, 1, 50, appdb)

    assert next(events)["type"] == "started"
    assert next(events) == {"type": "warning", "code": "cpu_only", "message": "No usable GPU"}
    next(events)
    assert stub_pipeline.required_models != []


def test_run_warns_once_when_the_audio_model_lands_on_the_cpu(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.placement_warning = "GPU too small"

    events = list(pipeline.run(PROFILE_ID, 2, 50, appdb))

    types = [event["type"] for event in events]
    assert types[types.index("analyzing") + 1] == "warning"
    assert [event for event in events if event["type"] == "warning"] == [
        {"type": "warning", "code": "cpu_only", "message": "GPU too small"}
    ]
    assert stub_pipeline.placement_checks == 1


def test_run_does_not_repeat_the_same_cpu_warning(appdb: AppDb, stub_pipeline, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("inference.get_hardware_warning", lambda: "No usable GPU")
    stub_pipeline.placement_warning = "No usable GPU"

    events = list(pipeline.run(PROFILE_ID, 2, 50, appdb))

    assert sum(event["type"] == "warning" for event in events) == 1


@pytest.mark.parametrize(
    ("backend", "expected"),
    [
        ("mlx", ["Qwen/Qwen3-8B-MLX-4bit", "FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit"]),
        ("gguf", ["Qwen/Qwen3-8B-GGUF", "scragnog/MOSS-Music-8B-Instruct-GGUF"]),
    ],
)
def test_run_requires_both_models_of_the_current_backend(
    appdb: AppDb, stub_pipeline, monkeypatch: pytest.MonkeyPatch, backend: str, expected: list[str]
) -> None:
    monkeypatch.setenv("MUSIC_RECS_BACKEND", backend)

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert stub_pipeline.required_models == expected


def test_run_downloads_models_before_searching(appdb: AppDb, stub_pipeline, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        pipeline, "download_missing_models", lambda model_ids: iter([{"type": "downloading_models", "models": []}])
    )

    types = [event["type"] for event in pipeline.run(PROFILE_ID, 1, 50, appdb)]

    assert types[:4] == ["started", "downloading_models", "queries", "fetching"]


def test_run_passes_exploration_to_the_analyzer(appdb: AppDb, stub_pipeline) -> None:
    list(pipeline.run(PROFILE_ID, 1, 77, appdb))

    assert stub_pipeline.analyzed[0] == ("a", "I like these genres: Rock. My favorite artists are Flume.", 77)


def test_run_without_a_saved_taste_raises(tmp_path: Path, stub_pipeline) -> None:
    with pytest.raises(RuntimeError, match="Set your taste first"):
        list(pipeline.run(PROFILE_ID, 1, 50, AppDb(tmp_path / "empty.db")))


def test_run_finishes_with_no_songs_found(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.found = []

    events = list(pipeline.run(PROFILE_ID, 3, 50, appdb))

    assert events[-1] == {"type": "done", "analyzed": 0, "recommended": 0, "count": 3}
    assert len(stub_pipeline.generated) == pipeline.MAX_ROUNDS


def test_run_generates_new_queries_when_a_round_falls_short(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.found_by_round = [["a"], ["b"]]
    stub_pipeline.verdicts["a"] = Verdict(False, 0.7)

    events = list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert [event["type"] for event in events] == [
        "started", "queries", "fetching", "analyzing", "scored", "queries", "fetching", "analyzing", "scored", "done",
    ]
    queries = [event["queries"][0]["query"] for event in events if event["type"] == "queries"]
    assert queries == ["generated", "generated2"]
    assert stub_pipeline.avoided == ["generated"]
    assert events[-1] == {"type": "done", "analyzed": 2, "recommended": 1, "count": 1}


def test_run_stops_when_a_round_brings_no_new_queries(appdb: AppDb, stub_pipeline, monkeypatch: pytest.MonkeyPatch) -> None:
    stub_pipeline.found = []
    monkeypatch.setattr("queries.generate_queries", lambda *args: [SimpleNamespace(query="Same", tier="familiar")])

    types = [event["type"] for event in pipeline.run(PROFILE_ID, 1, 50, appdb)]

    assert types == ["started", "queries", "fetching", "done"]


def test_run_shares_seen_artists_across_rounds(appdb: AppDb, stub_pipeline) -> None:
    stub_pipeline.found = []

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    sets = stub_pipeline.seen_artists_by_round
    assert len(sets) == pipeline.MAX_ROUNDS
    assert all(seen_artists is sets[0] for seen_artists in sets)


def test_run_avoids_frequent_artists_and_earlier_queries_in_later_rounds(appdb: AppDb, stub_pipeline) -> None:
    for i in range(pipeline.FREQUENT_ARTIST_RECOMMENDATIONS):
        appdb.add_song(PROFILE_ID, f"f{i}", "t", "Flume", "u", True, 0.9, "q")
    stub_pipeline.found = []

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert stub_pipeline.avoided_by_round == [
        ["Flume"],
        ["Flume", "generated"],
        ["Flume", "generated", "generated2"],
    ]


def test_run_avoids_artists_recommended_often(appdb: AppDb, stub_pipeline) -> None:
    for i in range(pipeline.FREQUENT_ARTIST_RECOMMENDATIONS):
        appdb.add_song(PROFILE_ID, f"f{i}", "t", "Flume", "u", True, 0.9, "q")
    appdb.add_song(PROFILE_ID, "m", "t", "Muse", "u", True, 0.9, "q")

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert stub_pipeline.avoided == ["Flume"]
    assert stub_pipeline.avoid_artists == {"flume"}


def test_run_blocks_disliked_artists(appdb: AppDb, stub_pipeline) -> None:
    appdb.save_taste(PROFILE_ID, TasteProfile(liked_genres=["Rock"], disliked_artists=["Muse", " Radiohead "]))

    list(pipeline.run(PROFILE_ID, 1, 50, appdb))

    assert stub_pipeline.blocked_artists == {"muse", "radiohead"}
