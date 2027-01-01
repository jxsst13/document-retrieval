"""The finder with stand-ins for the models: sizes, sorting, checks, the cache and failures."""
import json
from dataclasses import replace

from groundeddraft.finding.finder import Finder
from groundeddraft.models.http import ModelError, TooLong
from groundeddraft.settings import FinderSettings, load
from helpers import DECISION, DOC, LLM, ROOT, Q, Scorer, raises, writer


def test_every_request_fits_and_every_passage_is_asked_once():
    for limit, topics, most in ((30_000, 1, None), (30_000, 0, None), (8_000, 2, None), (30_000, 1, 25), (2_000, 1, None)):
        scorer = Scorer()
        finder = Finder(replace(DECISION, max_input_tokens=limit, topics_per_request=topics, max_questions=most), None, scorer=scorer)
        P = finder.passages(DOC)
        scores, requests = finder.scores(P, Q)
        assert requests == len(scorer.sent) and max(s for s, _ in scorer.sent) <= limit
        assert not most or max(n for _, n in scorer.sent) <= most
        assert all(set(s) == {p.id for p in P} for s in scores.values())


def test_too_long_is_cut_in_half_and_a_single_passage_gives_up():
    P = Finder(DECISION, None).passages(DOC)
    assert set(Finder(DECISION, None, scorer=Scorer(limit=9_000)).scores(P, Q)[0]["risks"]) == {p.id for p in P}
    raises(TooLong, lambda: Finder(DECISION, None, scorer=Scorer(limit=1)).scores(P, Q))


def test_sorting_and_who_decided():
    found = Finder(DECISION, LLM, scorer=Scorer(), writer=writer).find(DOC, Q)
    rows = {r["passage"]: (r["verdict"], r["by"]) for r in found["questions"]["risks"]["passages"]}
    assert rows["P3"] == ("evidence", "decision model") and rows["P10"] == ("evidence", "LLM")
    assert rows["P11"] == ("unsure", "LLM") and rows["P0"] == ("rejected", "decision model")
    without = Finder(DECISION, None, scorer=Scorer()).find(DOC, Q)
    assert {r["passage"] for r in without["questions"]["risks"]["passages"] if r["verdict"] == "unsure"} == {"P10", "P11"}
    json.dumps(found)


def test_a_failing_llm_keeps_the_evidence_and_says_so():
    for bad in (lambda *a: {"P10": True}, lambda *a: {"P10": True, "P12": True}, lambda *a: {"P10": 1, "P11": 0}, lambda *a: []):
        found = Finder(DECISION, LLM, scorer=Scorer(), writer=bad).find(DOC, Q)
        rows = {r["passage"]: r["verdict"] for r in found["questions"]["risks"]["passages"]}
        assert rows["P3"] == "evidence" and rows["P10"] == "unsure" and len(found["warnings"]) == 2


def test_answer_keeps_only_real_keys():
    finder = Finder(DECISION, LLM, scorer=Scorer(), writer=writer)
    found = finder.find(DOC, Q)
    answer = finder.answer(DOC, Q["risks"], found["questions"]["risks"])
    assert answer["statements"] == [{"text": "a", "passages": ["P3"]}] and len(answer["warnings"]) == 1
    small = Finder(DECISION, replace(LLM, max_input_tokens=1000), FinderSettings(evidence_from=.005, unsure_from=0), scorer=Scorer(), writer=writer)
    assert "did not fit" in small.answer(DOC, "x", small.find(DOC, Q)["questions"]["risks"])["warnings"][0]


def test_llm_requests_fit():
    sizes = []

    def measure(system, prompt, schema):
        sizes.append((len(system) + len(prompt)) / 4)
        return {k: False for k in schema["required"]}
    finder = Finder(DECISION, replace(LLM, max_input_tokens=5_000), FinderSettings(evidence_from=1, unsure_from=.005), scorer=Scorer(), writer=measure)
    assert not finder.find(DOC, Q)["warnings"] and max(sizes) <= 5_000


def test_cache_repeats_without_asking(tmp_path):
    scorer = Scorer()
    first = Finder(DECISION, LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q)
    asked = len(scorer.sent)
    assert Finder(DECISION, LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q) == first and len(scorer.sent) == asked
    Finder(replace(DECISION, model="other"), LLM, cache=tmp_path, scorer=scorer, writer=writer).find(DOC, Q)
    assert len(scorer.sent) == 2 * asked


def test_models_can_be_chosen_by_name():
    settings = load(ROOT / "settings.toml")
    assert Finder.from_settings(settings, decision="gemini", decision_tokens=12_000).decision.max_input_tokens == 12_000
    raises(ValueError, lambda: Finder.from_settings(settings, decision="nothing"))
    assert Finder.from_settings(settings, llm="sonnet", effort="high").llm.effort == "high"
    assert Finder.from_settings(settings, llm="gemini-flash", effort="high").llm.effort is None
    raises(ValueError, lambda: Finder.from_settings(settings, llm="sonnet", effort="huge"))


def test_a_decision_model_can_have_its_own_question_and_thresholds():
    settings = load(ROOT / "settings.toml")
    luna, gemini = (Finder.from_settings(settings, name).settings for name in ("luna", "gemini"))
    assert gemini == settings.finder and (luna.evidence_from, luna.ask) == (0.9, settings.decision["luna"].ask) and luna.passage_chars == gemini.passage_chars


def test_nothing_to_read_or_to_ask_is_refused():
    finder = Finder(DECISION, None, scorer=Scorer())
    assert "no text" in raises(ValueError, lambda: finder.find({"preamble": [], "sections": []}, Q))
    assert "no question" in raises(ValueError, lambda: finder.find(DOC, {"a": "  "}))
    found = finder.find(DOC, Q)["questions"]["risks"]
    assert "no LLM is chosen" in raises(ModelError, lambda: finder.answer(DOC, "x", found))


def test_no_evidence_gives_no_answer_and_asks_nobody():
    nothing = {"question": "x", "passages": [{"passage": "P3", "probability": .2, "verdict": "unsure", "by": "LLM"}]}
    answer = Finder(DECISION, LLM, writer=None).answer(DOC, "x", nothing)
    assert answer["statements"] == [] and "No evidence" in answer["missing"]


def test_a_failing_decision_model_stops_the_search():
    def down(text, questions):
        raise ModelError("down")
    assert raises(ModelError, lambda: Finder(DECISION, LLM, scorer=down, writer=writer).find(DOC, Q)) == "down"
