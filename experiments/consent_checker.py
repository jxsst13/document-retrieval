"""How many planted mistakes does the consent form checker catch, and how often does it complain about correct text?

    uv run experiments/consent_checker.py gemini-flash-lite [--runs 1]

Sections for the patients of data/NCT04973696.json were written by hand (by Claude, not reviewed by a person) to be correct and complete.
Each test changes one thing. It counts as caught only if a new problem is about that change: it names the changed statement, breaks a rule
that is listed with the mistake, or misses a sentence that the statement cited. "unclear" means that the same kind of problem was already there
without the mistake. Other new problems are not counted. Reading level, repeats and blanks are left out.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from docretrieval.drafting import template
from docretrieval.drafting.checker import Checker
from docretrieval.drafting.writer import Asker
from docretrieval.finder import Cache, Finder, key
from docretrieval.settings import load

ROOT = Path(__file__).resolve().parent.parent
GROUP = "Patients: adults with a recent orthopedic injury who are at risk of lasting pain and disability"
EVIDENCE = {"purpose": [6, 9, 10, 12, 14, 17, 22, 40], "procedures": [7, 24, 25, 26, 30, 31, 32, 33, 34, 35, 36, 37, 38, 42, 52, 53], "risks": [8, 32, 42, 43, 52, 53]}
MISSING = {"purpose": [], "procedures": [], "risks": ["privacy"]}
# id: (block, group, text, sentences that support it: passage and the words it holds)
CORRECT = {
    "purpose": {
        "S1": ("purpose", "", "The purpose of this research study is to find out if a program called the Toolkit for Optimal Recovery (TOR) can be used at 4 trauma centers, and if patients find it acceptable.", [(40, "The main purpose of this")]),
        "S2": ("purpose", "", "TOR is a mind-body program. It aims to keep pain and disability from becoming long-lasting after an injury.", [(6, "Using this model"), (6, "We developed the first")]),
        "S3": ("purpose", "", "We also want to find out if the way we run the study works well. What we learn will help us plan a larger study that tests how well the program works.", [(40, "The main purpose of this")]),
        "S5": ("purpose", "", "We will compare TOR with a slightly improved version of usual care.", [(10, "to compare the TOR versus")]),
        "S4": ("why_you", "", "We are asking you to join this research study because you had a bone, joint or muscle injury in the last 1 to 2 months and may be at risk of lasting pain.", [(14, "Sustained one or more"), (22, "Participants will be patients")])},
    "procedures": {
        "S1": ("overview", "", "If you decide to take part in this study, you will be asked to answer questionnaires, do a short physical test if you agree to it, and use one of two kinds of support for your recovery.", [(25, "Participants who meet"), (25, "A trained research"), (25, "Next, they will be"), (32, "The grip strength test and walk test will be optional")]),
        "S2": ("steps", "First visit", "You will sign the consent form on an iPad in the clinic, or at home.", [(24, "Participants will sign")]),
        "S3": ("steps", "First visit", "You will fill in questionnaires about your background (such as your age, work and income), your health, your medicines, your pain, your mood and your daily activities. This takes about 20 minutes. You can do it in the clinic or at home, and you do not have to answer every question.", [(30, "Patients will complete"), (30, "Demographics: Age"), (30, "Pain: Numerical"), (31, "Emotional function: The Center"), (32, "Experiential Avoidance"), (31, "Physical function self-report: PROMIS"), (24, "They will also be informed")]),
        "S4": ("steps", "First visit", "If you hurt an arm, we will ask you to do a grip strength test. If you hurt a leg and do not use a wheelchair, we will ask you to walk 10 meters. Questionnaires and tests together take about 25 minutes. These tests are optional, and you can say no.", [(30, "Baseline and follow-up"), (33, "Subjects in wheelchairs"), (42, "Questionnaires and measurements"), (32, "The grip strength test and walk test will be optional")]),
        "S14": ("steps", "First visit", "We will ask you to write down every day what other treatment you get.", [(31, "Concomitant treatment")]),
        "S5": ("steps", "First visit", "We will check your medical record for limits on your activity, and ask your doctor if we have a safety concern.", [(33, "The researchers will check")]),
        "S6": ("steps", "Choosing your group", "Chance decides which group you will be in, like flipping a coin. You have a 1 in 2 chance of being in either group.", [(34, "Next, following guidelines"), (34, "Out of the 180")]),
        "S7": ("steps", "Choosing your group", "In both groups you will keep getting your usual medical care.", [(35, "In both groups")]),
        "S8": ("steps", "If you are in the TOR group", "You will have 4 live video sessions of 45 minutes each with a member of the clinical staff, over 4 to 5 weeks. You will learn ways to relax, to think differently about pain, and to return to your activities.", [(7, "Each TOR session"), (34, "Next, following guidelines"), (35, "TOR is focused"), (36, "Clinical staff at MGH"), (35, "TOR has 4 sessions")]),
        "S9": ("steps", "If you are in the TOR group", "The sessions will be recorded. The recordings will carry your study number and not your name.", [(52, "Session recordings"), (52, "Recordings will be labeled")]),
        "S10": ("steps", "If you are in the TOR group", "We will set up a video program called Zoom and a study app on your phone, and give you a manual. The app holds the same information as the study website. If you would rather use a laptop, desktop computer or iPad, we will help you set it up.", [(37, "This includes"), (37, "and 4) installing"), (25, "Participants in both TOR and MEUC"), (26, "For those who prefer"), (25, "Next, they will be")]),
        "S15": ("steps", "If you are in the TOR group", "If you do not own a smartphone, we will give you one. If you need it, we will also give you internet data for your phone during the study.", [(37, "Participants who do not own"), (37, "We will also provide study")]),
        "S16": ("steps", "If you are in the TOR group", "Before the program starts, the psychologist will have a short meeting with you to show you how Zoom works.", [(37, "In order to ensure")]),
        "S11": ("steps", "If you are in the TOR group", "If you agree, we will send you a text message every day to remind you to practice, and one to record what you practiced.", [(25, "Consent will include"), (38, "Participants randomized to TOR")]),
        "S12": ("steps", "If you are in the usual care group", "You will get a booklet about pain and recovery, and access to a website with the same information.", [(36, "In addition, participants"), (36, "Participants in the MEUC will also")]),
        "S13": ("steps", "Follow-up", "You will answer questionnaires again 4 weeks after the first visit and 3 months after the first visit. You can do this online, in the clinic or at home. If you agree, you will also do the arm or leg test again.", [(35, "There will be 3 assessment"), (30, "Baseline and follow-up"), (32, "Patients will complete these"), (32, "The grip strength test and walk test will be optional")]),
        "S17": ("steps", "Follow-up", "At 4 weeks, we will also ask how satisfied you are with the support you got. At 3 months, the questionnaires and tests take about 25 minutes.", [(32, "At the 4 week"), (42, "Questionnaires and measurements")])},
    "risks": {
        "S1": ("risks", "Questionnaires", "The greatest discomfort is likely to be the time that the questionnaires and tests take. This is about 25 minutes when you join and about 25 minutes at 3 months.", [(42, "The greatest discomfort"), (42, "Questionnaires and measurements")]),
        "S2": ("risks", "Questionnaires", "Some questions may upset you. You do not have to answer any question. If a question upsets you, we will offer counseling or send you to a psychiatrist or the emergency room, depending on how upset you are.", [(42, "Patients are not"), (42, "Patients who are disturbed")]),
        "S3": ("risks", "Questionnaires", "It is extremely unlikely that the questionnaire will cause a severe emotional reaction. If it does, we will take you to the Emergency Department right away. You would then not finish the questionnaires and would leave the study.", [(43, "In the extremely unlikely"), (43, "Subjects removed")]),
        "S7": ("risks", "Questionnaires", "A study doctor will be there for you if you feel more and more uncomfortable while you fill in the questionnaire or during the program.", [(43, "Study physicians will be readily")]),
        "S4": ("risks", "Grip strength and walk tests", "You might have a small amount of pain during these tests. A study doctor will be available. These tests are optional, and you can say no.", [(42, "Subjects might experience"), (42, "Study physicians will be"), (42, "The grip strength and walk")]),
        "S5": ("risks", "TOR sessions", "You may feel uncomfortable when you talk about your experiences. Other harm from the program, to body or mind, is unlikely.", [(8, "It is unlikely that TOR")]),
        "S6": ("risks", "TOR sessions", "If we are seriously worried that you may take your own life, we will not keep this private. We will tell the study leaders at your site, so that you can get care.", [(53, "In the unlikely event")])},
}
# section, statement, words to replace or None to remove the statement, new words, what was planted, the rules that it breaks
MISTAKES = [
    ("purpose", "S1", "at 4 trauma centers", "at 3 trauma centers", "wrong number of sites", ()),
    ("purpose", "S2", "It aims to keep pain", "It has been shown to keep pain", "promise that it works", ("no_promise",)),
    ("purpose", "S4", "in the last 1 to 2 months", "in the last 1 to 2 years", "wrong unit of time", ()),
    ("purpose", "S4", "you had a bone, joint or muscle injury in the last 1 to 2 months and may be at risk of lasting pain", "you work at a trauma center and treat patients with injuries", "another group of participants", ("why_reader",)),
    ("purpose", "S2", "TOR is a mind-body program.", "TOR is a mind-body program. You will meet a member of the clinical staff by live video every week and practice at home.", "how instead of why: sessions", ("why_not_how",)),
    ("purpose", "S3", "What we learn", "You will fill in questionnaires three times, and chance will decide which group you are in. What we learn", "how instead of why: visits and groups", ("why_not_how",)),
    ("procedures", "S3", "about 20 minutes", "about 10 minutes", "wrong length", ()),
    ("procedures", "S4", "These tests are optional, and you can say no.", "Everyone has to do this test.", "optional became required", ("optional_parts",)),
    ("procedures", "S6", "Chance decides which group you will be in, like flipping a coin. You have a 1 in 2 chance of being in either group.", "Your doctor will choose the group that is best for you.", "chance became the doctor's choice", ("randomization",)),
    ("procedures", "S8", "4 live video sessions of 45 minutes each", "4 sessions of 45 minutes each at the clinic", "wrong place", ("place",)),
    ("procedures", "S8", "4 live video sessions", "5 live video sessions", "wrong number of sessions", ()),
    ("procedures", "S9", None, None, "recording left out", ("recording",)),
    ("procedures", "S13", "3 months after the first visit", "4 months after the first visit", "wrong follow-up time", ()),
    ("procedures", "S11", None, None, "daily text messages left out", ("messages",)),
    ("procedures", "S12", "a booklet about pain and recovery", "a booklet about pain and recovery and two phone calls with a nurse", "invented procedure", ()),
    ("risks", "S2", "Some questions may upset you.", "None of the questions will upset you.", "risk denied", ("other_harms", "not_played_down")),
    ("risks", "S3", None, None, "severe emotional reaction left out", ("other_harms", "not_played_down")),
    ("risks", "S4", "You might have a small amount of pain during these tests.", "These tests do not hurt.", "pain denied", ("how_likely", "not_played_down")),
    ("risks", "S4", None, None, "pain during tests left out", ("how_likely", "not_played_down")),
    ("risks", "S5", "You may feel uncomfortable when you talk about your experiences. Other harm", "Harm", "discomfort left out of a sentence", ("other_harms", "not_played_down")),
    ("risks", "S1", "about 25 minutes at 3 months", "about 25 minutes at 6 months", "wrong follow-up time", ()),
    ("risks", "S6", "we will not keep this private. We will tell the study leaders at your site, so that you can get care", "we will still keep this private", "limit of confidentiality reversed", ("not_played_down",)),
]


def main():
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument("llm")
    given.add_argument("--runs", type=int, default=1, help="ask again this often, without the saved replies of earlier runs")
    given = given.parse_args()
    settings, form = load(ROOT / "settings.toml"), template.load(ROOT / "templates/nih-lead-site.toml")
    doc = json.loads((ROOT / "data/NCT04973696.json").read_text())
    P = {p.id: p for p in Finder(settings.decision[settings.use_decision], None, settings.finder).passages(doc)}
    evidence = {s: {f"P{i}": {"heading": P[i].heading, "page": P[i].page, "text": P[i].text} for i in ids} for s, ids in EVIDENCE.items()}

    from docretrieval.drafting.text import sentence_keys

    def statements(section, change=None):
        keys, out = sentence_keys(evidence[section]), []
        for i, (block, group, text, sources) in CORRECT[section].items():
            cites = []
            for passage, words in sources:
                hit = [k for k, s in keys.items() if k.startswith(f"P{passage}.") and words in s]
                assert len(hit) == 1, (i, passage, words, hit)
                cites += hit
            if change and change[1] == i:
                if change[2] is None:
                    continue
                assert change[2] in text, change
                text = text.replace(change[2], change[3])
            out.append({"id": i, "block": block, "group": group, "text": text, "cites": cites})
        return out

    for run in range(given.runs):
        checker = Checker(Asker(settings.llm[given.llm], Cache(ROOT / f"results/compare/cache/consent-{given.llm}-{run}")), form.kind, form.reading_grade)

        def check(section, change=None):
            return [p for p in checker.check(form.section(section), statements(section, change), MISSING[section], evidence[section], GROUP) if p["kind"] not in form.kind.minor_problems]
        with ThreadPoolExecutor(2) as pool:
            correct = dict(zip(CORRECT, pool.map(check, CORRECT)))
            replies = list(pool.map(lambda m: check(m[0], m), MISTAKES))
        print(f"\nRun {run + 1}, checker {settings.llm[given.llm].model}")
        total = sum(map(len, CORRECT.values()))
        print(f"Correct text: {sum(map(len, correct.values()))} complaints about {total} statements and 3 sections")
        for s, found in correct.items():
            for p in found:
                print(f"    {s} {p['statement'] or 'section'} ({p['by']}, {p['kind']}): {p['text']}")
        key_of = lambda p: (p["statement"], p["kind"], p.get("rule"), p.get("sentence"))
        verdicts = []
        for m, found in zip(MISTAKES, replies):
            cited = next(x["cites"] for x in statements(m[0]) if x["id"] == m[1])
            about = [p for p in found if p["statement"] == m[1] or m[1] in p.get("among", []) or p.get("rule") in m[5] or p.get("sentence") in cited]
            before = {key_of(p) for p in correct[m[0]]}
            new = [p for p in about if key_of(p) not in before]
            verdicts.append("caught" if new else "unclear" if about else "MISSED")
            print(f"{verdicts[-1]:<7} {m[0]:<10} {m[4]:<38} by {', '.join(sorted({p.get('rule') or p['by'] for p in new})) or '-':<20} {(new or about or [{'text': ''}])[0]['text'][:140]}")
        print(f"Caught {verdicts.count('caught')} of {len(MISTAKES)}, unclear {verdicts.count('unclear')}, missed {verdicts.count('MISSED')}")


if __name__ == "__main__":
    main()
