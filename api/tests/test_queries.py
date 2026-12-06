import pytest
import queries
from queries import GeneratedQuery, allocate_tiers, generate_queries


@pytest.mark.parametrize("exploration", [0, 25, 50, 75, 100])
@pytest.mark.parametrize("count", [0, 1, 5, 6])
def test_allocate_tiers_returns_count_known_tiers(count: int, exploration: int) -> None:
    tiers = allocate_tiers(count, exploration)

    assert len(tiers) == count
    assert set(tiers) <= set(queries.TIER_INSTRUCTIONS)


def test_allocate_tiers_extremes_use_a_single_tier() -> None:
    assert allocate_tiers(6, 0) == ["familiar"] * 6
    assert allocate_tiers(6, 100) == ["adventurous"] * 6


def test_allocate_tiers_splits_evenly_at_midpoint() -> None:
    tiers = allocate_tiers(8, 50)

    assert {tier: tiers.count(tier) for tier in queries.TIER_INSTRUCTIONS} == {"familiar": 2, "adjacent": 4, "adventurous": 2}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('["Tame Impala", "Flume"]', ["Tame Impala", "Flume"]),
        ('Sure! ```json\n["  BORNS ", ""]\n```', ["BORNS"]),
        ('["a", 1, null, "b"]', ["a", "b"]),
        ("no array here", []),
        ("[not json]", []),
    ],
)
def test_parse_extracts_non_empty_strings(text: str, expected: list[str]) -> None:
    assert queries._parse(text) == expected


def test_build_prompt_lists_each_tier_in_order() -> None:
    prompt = queries._build_prompt("indie rock", ["familiar", "adventurous"], [])

    assert "My musical taste is: indie rock" in prompt
    assert f"1. {queries.TIER_INSTRUCTIONS['familiar']}" in prompt
    assert f"2. {queries.TIER_INSTRUCTIONS['adventurous']}" in prompt
    assert "JSON array of 2 strings" in prompt


def test_get_fallback_queries_uses_liked_artists() -> None:
    artists = ["Tame Impala", "Flume", "Mac Miller, Jr."]

    assert queries._get_fallback_queries("taste", artists) == artists


def test_get_fallback_queries_truncates_taste_without_artists() -> None:
    assert queries._get_fallback_queries("x" * 150, []) == ["x" * 100]


@pytest.fixture
def stub_model(monkeypatch: pytest.MonkeyPatch):
    unloaded: list[bool] = []
    monkeypatch.setattr(queries, "unload_model", lambda: unloaded.append(True))
    return unloaded


def test_generate_text_asks_the_query_model_for_a_token_budget_per_query(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []

    class FakeQueryModel:
        def generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
            calls.append((prompt, max_tokens, temperature))
            return "text"

        def unload(self) -> None:
            calls.append("unload")

    monkeypatch.setattr(queries, "get_query_model", FakeQueryModel)

    assert queries._generate_text("prompt", 3) == "text"
    queries.unload_model()

    assert calls == [("prompt", 3 * queries.TOKENS_PER_QUERY, queries.TEMPERATURE), "unload"]


def test_generate_queries_pairs_parsed_queries_with_tiers(monkeypatch: pytest.MonkeyPatch, stub_model: list[bool]) -> None:
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: '["A", "B"]')

    result = generate_queries("taste", [], 0, 2)

    assert result == [GeneratedQuery("A", "familiar"), GeneratedQuery("B", "familiar")]
    assert stub_model == [True]


@pytest.mark.usefixtures("stub_model")
def test_generate_queries_pads_with_fallback_when_model_returns_too_few(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: "garbage")
    taste = "My favorite artists are Flume."

    result = generate_queries(taste, ["Flume"], 100, 3)

    assert result == [GeneratedQuery("Flume", "familiar")]


@pytest.mark.usefixtures("stub_model")
def test_generate_queries_drops_duplicates_and_pads_with_unused_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: '["Flume", "flume", "Muse"]')

    result = generate_queries("taste", ["FLUME", "Tame Impala"], 0, 3)

    assert result == [
        GeneratedQuery("Flume", "familiar"),
        GeneratedQuery("Muse", "familiar"),
        GeneratedQuery("Tame Impala", "familiar"),
    ]


@pytest.mark.usefixtures("stub_model")
def test_generate_queries_ignores_extra_queries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: '["A", "B", "C"]')

    assert [generated_query.query for generated_query in generate_queries("taste", [], 0, 2)] == ["A", "B"]


def test_generate_queries_asks_model_to_avoid_artists_and_drops_them(monkeypatch: pytest.MonkeyPatch, stub_model: list[bool]) -> None:
    prompts: list[str] = []
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: prompts.append(prompt) or '["Flume", "Muse"]')

    result = generate_queries("taste", [], 0, 2, ["flume"])

    assert "avoid them: flume." in prompts[0]
    assert [generated_query.query for generated_query in result] == ["Muse", "taste"]


@pytest.mark.usefixtures("stub_model")
def test_generate_queries_uses_avoided_fallback_artists_last(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(queries, "_generate_text", lambda prompt, count: "garbage")

    result = generate_queries("taste", ["Flume", "Muse"], 0, 2, ["Flume"])

    assert [generated_query.query for generated_query in result] == ["Muse", "Flume"]
