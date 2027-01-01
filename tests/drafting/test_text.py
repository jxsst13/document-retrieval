"""Numbers, times, sentences and the reading level."""
from groundeddraft.drafting import text
from helpers import PASSAGES


def test_words_and_numbers():
    assert text.numbers("forty-five minutes, 3 visits, twenty weeks^23, 24 and one more, 1,200 mg") == {45, 3, 20, 1200}
    assert text.times("a 45-minute visit, one to two months^3. Then 1-2 weeks") == {(45, "minute"), (1, "month"), (2, "month"), (1, "week"), (2, "week")}
    assert text.times("visits at weeks 16 and 24 (4 and 12 weeks after). Day 3, 5 people") == {(16, "week"), (24, "week"), (4, "week"), (12, "week"), (3, "day")}
    assert text.grade("We will ask you to walk. It takes ten minutes.") < 4 < 12 < text.grade("Participation necessitates comprehensive psychological questionnaires administered longitudinally.")
    assert text.sentence_keys(PASSAGES)["P7.2"] == "Each visit takes 45 minutes of time."


def test_the_same_time_written_in_another_way_is_no_problem():
    assert text.numbers("at 4:30 p.m. and 10 p.m.") <= text.numbers("at 16:30 and 22:00 ± 1 hour") and text.numbers("a ratio of 2:1") == {2}
    assert text.times("Visit (60 min.), 2 hr. of use, 30 s at a time, 5 meters") == {(60, "minute"), (2, "hour"), (30, "second")}
    assert {(30, "day")} <= text.times("from day + 30") and {(14, "day"), (21, "day")} <= text.times("Day 14 – 21: returned")
    assert {(5, "day"), (30, "day")} <= text.times("Days – 5, 0, 1, 2, 30 (±3 days)") and (500, "day") not in text.times("on Day 4, 500 mg")
    assert text.times("a 15-minute 3-Month Session") == {(15, "minute"), (3, "month")}
