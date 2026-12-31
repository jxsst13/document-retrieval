"""The eight other sections with written parts, for the patients of the anakinra study (NCT04025554). Nobody is paid in it, so "payment" has none.
The text was corrected on 31 December 2026, after Sonnet found four real weaknesses in the first one (results/consent/checker-anakinra-sonnet-first-text.md)."""
DOC = "data/consent-forms/NCT04025554-protocol.json"
GROUP = "Patients: adults with multiple sclerosis (MS) who have long-lasting inflamed lesions in the brain"
EVIDENCE = {"key_information": [2, 10, 34, 35, 36, 46, 47, 56, 58, 59, 60, 71, 92, 106], "duration": [2, 34, 35, 36, 45, 51], "number": [2, 30, 84],
            "benefits": [23, 92], "options": [106], "findings": [38, 51, 92], "withdrawal": [2, 35, 46, 50, 73, 76, 77, 78, 79, 102], "costs": [113]}
MISSING = {"costs": ["costs"]}
CHOICES = {"benefits": {"benefit": {"option": "might_not"}}}
# id: (block, group, text, sentences that support it: passage and the words it holds)
CORRECT = {
    "key_information": {
        "S1": ("summary", "", "This study tests if a drug called anakinra changes a sign on brain scans that shows long-lasting inflammation in multiple sclerosis (MS). It also tests if anakinra is safe for people with MS.", [(10, "The purpose of this protocol"), (2, "The overall goal")]),
        "S2": ("summary", "", "Anakinra is approved for other diseases. Its use in MS is still being tested.", [(56, "Anakinra is FDA-approved"), (56, "Its use in MS")]),
        "S3": ("summary", "", "You will give yourself a shot of anakinra under the skin every day for up to 12 weeks. You start with 100 mg a day. If you tolerate it well, the dose goes up every 4 weeks, to at most 300 mg a day.", [(2, "In this open label"), (47, "Within one week"), (47, "The dose will be escalated")]),
        "S4": ("summary", "", "You will have a first visit, visits every 4 weeks during treatment, and 2 follow-up visits. The last one is at week 24. If you stop the drug early, they are 4 and 12 weeks after you stop. A visit may last up to one full day.", [(46, "The baseline visit"), (2, "Study visits will occur"), (35, "At that time"), (35, "Should early drug"), (36, "All study-related visits")]),
        "S5": ("summary", "", "Visits include MRI scans, blood tests and a lumbar puncture, which takes fluid from your lower back with a needle.", [(34, "Participants will return"), (46, "The baseline visit"), (46, "If the LP"), (71, "Mild lower back pain")]),
        "S6": ("summary", "", "Common side effects of anakinra are skin reactions where you inject it, colds, headache, nausea and diarrhea.", [(58, "The most common"), (58, "of these, 73%")]),
        "S7": ("summary", "", "Anakinra can also cause serious infections, low blood cell counts and severe allergic reactions. The lumbar puncture can cause back pain and a headache.", [(59, "Anakinra has been associated"), (60, "A decrease in total"), (60, "Hypersensitivity reactions"), (71, "Mild lower back pain"), (71, "In approximately one third")]),
        "S8": ("summary", "", "You might not benefit from this study. You may benefit if anakinra lowers the inflammation.", [(92, "Participants may benefit")]),
        "S9": ("summary", "", "No medicine is approved for this kind of inflammation. You can take your approved MS medicines with or without this study. Your own doctor may also prescribe anakinra for you.", [(106, "There are currently no therapies"), (106, "Participants are not required"), (106, "Anakinra, the study drug")])},
    "duration": {
        "S1": ("duration", "", "If you agree to take part in this study, your involvement is expected to last for about 24 weeks after you start the study drug.", [(35, "At that time")]),
        "S2": ("duration", "", "You will have a first visit, then visits at weeks 4, 8 and 12 while you take the drug. Follow-up visits are at weeks 16 and 24.", [(34, "Prospective participants"), (34, "Participants will return"), (35, "The final on-treatment"), (35, "At that time")]),
        "S3": ("duration", "", "A visit may last up to one full day. If that suits you better, a visit can be split over several days.", [(36, "All study-related visits"), (36, "If more convenient")]),
        "S4": ("duration", "", "We will also call you 24 to 48 hours after your first dose.", [(34, "Participants will have a scheduled")]),
        "S5": ("duration", "", "If you stop the drug early, the follow-up visits are 4 and 12 weeks after you stop.", [(35, "Should early drug")])},
    "number": {
        "S1": ("total", "", "We plan to enroll up to 10 people with MS in this study.", [(30, "This protocol will enroll")])},
    "benefits": {
        "S1": ("possible", "", "However, the potential benefit to you might be less inflammation in your brain, if anakinra works for this. We do not know if it will.", [(92, "Participants may benefit"), (23, "As there are no prior data")]),
        "S2": ("others", "", "In the future, other people might benefit from this study because we may learn if anakinra can treat this kind of inflammation in MS.", [(23, "Restriction of the study"), (92, "Participants may benefit")])},
    "options": {
        "S1": ("options", "", "Instead of being in this study, you could take medicines that are approved for MS. You can also keep taking them if you join. They are made to limit new lesions and relapses. They are not made to heal the long-lasting lesions we study.", [(106, "Participants are not required")]),
        "S2": ("options", "", "No treatment is approved for these long-lasting lesions.", [(106, "There are currently no therapies")]),
        "S3": ("options", "", "You could also get anakinra without joining this study. It is approved for other diseases, and your own doctor may prescribe it.", [(106, "Anakinra, the study drug")])},
    "findings": {
        "S1": ("results", "", "We may discuss the results of your research tests with you.", [(38, "Since this is an open-label")]),
        "S2": ("results", "", "If you ask, we may also share some of your study data with you or your doctor. The study team decides which data.", [(51, "At the discretion")]),
        "S3": ("results", "", "If we learn something during the study that may be important for your health, we will tell you.", [(92, "In addition, if we learn")])},
    "withdrawal": {
        "S1": ("reasons", "Reasons we may stop the study drug", "You have serious side effects, or you do not tolerate the drug well.", [(50, "Dose Limiting Toxicity"), (76, "Refusal to escalate"), (77, "Development of any treatment-related")]),
        "S2": ("reasons", "Reasons we may stop the study drug", "You become pregnant.", [(50, "The patient is found"), (76, "Pregnancy will constitute")]),
        "S3": ("reasons", "Reasons we may stop the study drug", "Your brain scan shows that the sign of inflammation is gone.", [(50, "Efficacy Study Endpoint"), (79, "For the purposes of dose escalation")]),
        "S4": ("reasons", "Reasons we may stop the study drug", "Your MS gets worse. For example, you have a relapse, you do worse on tests at two visits, or a scan shows new or larger lesions.", [(77, "Any confirmed sustained"), (77, "Relapses may constitute"), (78, "Appearance of new")]),
        "S5": ("reasons", "Reasons we may stop the study drug", "The study doctor decides to stop for medical reasons, for administrative reasons, or because you do not follow the study plan.", [(76, "Patients may be discontinued")]),
        "S6": ("reasons", "Reasons we may end your participation", "You cannot tolerate the lumbar puncture at the first visit.", [(46, "The baseline visit"), (46, "If the LP")]),
        "S7": ("reasons", "Reasons we may stop the study drug", "The whole study is stopped because the drug harmed people.", [(102, "If the SAEs are determined"), (102, "In this event")]),
        "S8": ("reasons", "What happens then", "We will ask you to come to follow-up visits 4 and 12 weeks after your last dose.", [(35, "Should early drug"), (78, "These subjects will remain")]),
        "S9": ("reasons", "What happens then", "If a side effect made you stop, we will follow you until it is gone or stable.", [(78, "If discontinuation was because of an AE")]),
        "S10": ("reasons", "What happens then", "If you stopped because of pregnancy, we will follow you until after the birth.", [(78, "If the discontinuation was because of pregnancy")])},
    "costs": {
        "S1": ("costs", "", "We may pay for your travel and a place to stay if you come from out of town or if it is hard for you to travel to NIH. We may then also pay a fee for a person who travels with you.", [(113, "Travel/lodging"), (113, "In such cases")])},
}
# section, statement, words to replace or None to remove the statement, new words, what was planted, the rules that it breaks
MISTAKES = [
    ("key_information", "S1", "tests if a drug called anakinra changes", "uses a drug called anakinra that has been shown to improve", "promise that it works", ("no_promise",)),
    ("key_information", "S2", "Its use in MS is still being tested.", "It is also approved for MS.", "wrong approval", ()),
    ("key_information", "S3", "give yourself a shot of anakinra under the skin", "take anakinra as a pill", "shots became pills", ()),
    ("key_information", "S3", "at most 300 mg", "at most 400 mg", "wrong dose", ()),
    ("key_information", "S5", " and a lumbar puncture, which takes fluid from your lower back with a needle", "", "lumbar puncture left out of a sentence", ("decision",)),
    ("key_information", "S7", None, None, "serious risks left out", ("decision",)),
    ("key_information", "S8", "You might not benefit from this study. You may benefit if anakinra lowers", "You will benefit from this study because anakinra lowers", "sure benefit", ("no_promise",)),
    ("duration", "S1", "about 24 weeks", "about 12 weeks", "follow-up not counted", ("total_time",)),
    ("duration", "S2", "weeks 16 and 24", "weeks 16 and 20", "wrong follow-up week", ()),
    ("duration", "S2", " Follow-up visits are at weeks 16 and 24.", "", "follow-up visits left out", ("total_time", "visits")),
    ("duration", "S3", "A visit may last up to one full day.", "Most visits are short.", "visits made short", ("visits",)),
    ("duration", "S4", "We will also call you", "You will also come back to the clinic", "phone call became a visit", ()),
    ("number", "S1", "up to 10 people", "up to 5 people", "people who finish, not who join", ("total",)),
    ("number", "S1", "people with MS", "people with rheumatoid arthritis", "another disease", ("total",)),
    ("benefits", "S1", "if anakinra works for this. We do not know if it will.", "because anakinra works well for this.", "promise that it works", ("no_promise",)),
    ("benefits", "S1", "We do not know if it will.", "We do not know if it will. You will also get free MRI scans.", "free tests as a benefit", ("no_payment",)),
    ("benefits", "S2", "we may learn if anakinra can treat this kind of inflammation in MS", "we will find a cure for MS", "sure cure for others", ("no_promise",)),
    ("options", "S3", None, None, "anakinra outside the study left out", ("same_treatment", "alternatives")),
    ("options", "S3", "You could also get anakinra without joining this study. It is approved for other diseases, and your own doctor may prescribe it.", "You can get anakinra only in this study.", "anakinra only in the study", ("same_treatment",)),
    ("options", "S1", "You can also keep taking them if you join.", "You would have to stop taking them to join.", "must stop other medicines", ()),
    ("options", "S2", "No treatment is approved", "Several treatments are approved", "approved treatments invented", ()),
    ("findings", "S1", "We may discuss", "We will not discuss", "results refused", ("results",)),
    ("findings", "S2", "If you ask, we may also share some of", "We will send you all of", "all data without asking", ()),
    ("findings", "S3", None, None, "health findings left out", ("results",)),
    ("withdrawal", "S2", None, None, "pregnancy left out", ("reasons",)),
    ("withdrawal", "S4", None, None, "MS gets worse left out", ("reasons",)),
    ("withdrawal", "S5", "or because you do not follow the study plan", "or because you miss one visit", "invented reason", ()),
    ("withdrawal", "S8", "4 and 12 weeks after", "4 and 8 weeks after", "wrong follow-up time", ("after",)),
    ("withdrawal", "S9", "we will follow you until it is gone or stable", "your own doctor will care for you and we will not follow you", "follow-up denied", ("after",)),
    ("costs", "S1", "We may pay", "We will always pay", "may became always", ()),
    ("costs", "S1", "We may pay for your travel and a place to stay if you come from out of town or if it is hard for you to travel to NIH. We may then also pay a fee for a person who travels with you.", "You have to pay for your own travel and a place to stay.", "travel costs denied", ()),
]
