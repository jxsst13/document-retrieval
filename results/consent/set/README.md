# The fair test: the untouched half, 1 January 2027

The five studies that nobody had read or drafted, drafted once with the rules frozen at commit `0bb1ef4`. $3.17 for the LLMs. The rules were written on the
other half, so this is the check for overfitting. Read by Claude against the protocols and the consent forms really used; no person has reviewed the drafts.

| Study | Pages | Cost | Statements | Must fix | Of these, numbers that are right | Reading level |
|---|---|---|---|---|---|---|
| NCT04472611, two drugs for COVID-19 | 73 | $0.80 | 54 | 4 | 1 | 9.6 |
| NCT06959563, HPV and BCG vaccine mix | 15 | $0.26 | 24 | 4 | 1 | 7.2 |
| NCT05337696, spine implant | 51 | $0.62 | 47 | 4 | 2 | 8.5 |
| NCT04037254, niraparib with radiation | 80 | $1.03 | 76 | 16 | 3 | 9.3 |
| NCT03961061, weight program for teenagers | 16 | $0.46 | 35 | 7 | 1 | 10.3 |

- **Must-fix notes:** 35 on 236 statements (7.0 per form), against 31 on 294 (6.2 per form) in the third drafts of the development half, and 15 per form in its first
  drafts. The median is 4 here and 5 there. The difference comes from NCT04037254, which puts two phases with different groups into one form.
- **Old mistakes did not come back:** no text speaks about the protocol, no judge's note is longer than 20 words, and FDA status is right or has a note.
- **Agrees with the real forms** where both give it: doses, numbers of people, visits, follow-up and study length. Payment "none" in NCT04472611 is right.

## What it got wrong

1. All 8 notes from the number check are false alarms: "Twenty-one days", "day 30 and six months", "months 1, 2, 3 ...", 50% for 1:1, 160 for 80 pairs, 56 days as
   8 weeks, "9,4%", "first two months".
2. The number of people can be a bare "160", "180" or "30 people; four sites." (3 of 5, and 1 of 5 in the development half).
3. One form for everyone: NCT04037254 mixes phase 1 and phase 2, where the real study used a form for phase 1 alone. NCT03961061 speaks to caregiver and
   teenager at once.
4. No note when two sections disagree: NCT04472611 gives the heart MRI at 60 days after joining and at 30 days after discharge. The protocol says both.
5. NCT04037254 leaves open who gives permission, although the protocol allows a representative. NCT03961061 misses the small gifts.
6. NCT06959563 and NCT03961061 give no side effects, because the protocols describe none. Both have a note that says so.

# The development half, 31 December 2026

Second drafts of the same five studies, after general changes to the rules. The files here are the second drafts; the first drafts are in the
git history, and what was wrong with them is below.

| Study | Statements | Words | On risks | On procedures | Serious notes left | Who gives permission |
|---|---|---|---|---|---|---|
| NCT03990571 | 108 → 85 | 3394 → 2977 | 38 → 32 | 28 → 20 | 23 → 15 | open → adults |
| NCT05108805 | 96 → 86 | 3171 → 2941 | 19 → 11 | 48 → 44 | 29 → 22 | open → adults |
| NCT04089761 | 65 → 56 | 1981 → 1859 | 6 → 6 | 27 → 21 | 7 → 3 | open → a parent |
| NCT06030206 | 84 → 63 | 2677 → 2260 | 17 → 11 | 25 → 23 | 12 → 7 | open → adults |
| NCT07231380 | 40 → 32 | 1207 → 1085 | 4 → 4 | 14 → 11 | 4 → 6 | open → a representative |

- Statements that mention the protocol: 18 → 0. Code checks this now.
- A note names the treatments and procedures whose risks the protocol leaves out, and the document it refers to, such as the package inserts for
  the chemotherapy in NCT05108805. The person adds those risks; the writer is not asked to.
- Planted mistakes with GPT-6.1 Sol: 30 of 31 caught with 5 complaints about correct text (first rules: 30 and 9), and 22 of 22 with 8.
  Outputs: `../checker-anakinra-sol-second-rules.txt`, `../checker-orthopedic-sol-second-rules.txt`.
- Of the 9 notes "Not in the cited sentences" in NCT05108805, 8 were false: "16:30" against "4:30 p.m.", "day + 30" against "Day 30", or days that
  stand in the heading. The code check now knows these; the ninth is a number the writer worked out. The drafts here were made before that.
- An attempt in between cut the risks of NCT03990571 to 8 statements and lost birth control for men and several side effects. A rule on birth
  control fixed the first. The number of risk statements still differs from run to run (8 and 32), so length is not settled.
- Still open: 44 statements on procedures in NCT05108805; NCT03990571 leaves out severe low blood counts and NCT05108805 bladder bleeding from the
  chemotherapy (both have a note).
- These are the studies that the rules were changed on, so the numbers do not show how the rules do on new protocols. The fair test above does.

## Third draft of NCT05108805

After Jiyeon's review of the second draft: FDA status in plain words, repeats judged by the checker instead of counting shared words, and short
notes that say what to do. Only this study was drafted again ($1.03). The file in this folder is the third draft.

- Serious notes 22 → 9. The checker's notes: 9 to 109 words → 13 to 20, with the evidence and lists below them. Statements 86 → 80.
- The section on purpose now says that YESCARTA is approved, and that the patch is investigational and may be tested.
- Reading level by our own estimate: 9.3, and 10.6 for the form the study really used. Over the five studies: drafts 7.6 to 9.4, real forms 8.7 to
  10.6. The real forms include their fixed wording, the drafts only what the app wrote.
- The notes from code and their places in Word were refreshed afterwards without asking a model.
- Checked once more with plainer notes ($0.30, `experiments/consent_recheck.py`), the text unchanged: 16 notes instead of 9. The same text
  gets different notes from one check to the next, and the version kept while drafting is the one with the fewest. A new note is a real conflict
  in the protocol: a nurse visit at 4:30 p.m. (page 62) or a video visit (page 24).
- Checked a third time with notes sorted into "must fix" and "nice to have" ($0.32, saved here): 9 must be fixed, 1 is nice to have, plus one on
  the reading level. The note on missing risks now lists the two chemotherapy drugs and their package inserts, which the drafting round had missed.
- Planted mistakes with the sorting: 28 of 31 caught and 3 unclear, and all 28 were "must fix" (`../checker-anakinra-sol-must-fix.txt`).
- Tests with GPT-6.1 Sol: 9 of 9 planted repeats, right on 8 of 10 pairs that word counting had flagged (`../checker-repeats-sol.txt`); planted
  mistakes 29 of 31 with 2 unclear, and 22 of 22, with 8 and 9 complaints about correct text (`../checker-*-sol-short-notes.txt`).

## Third drafts of the other four

The rules that came from the review of NCT05108805, tried on the four studies they were not made on ($2.52). Second draft → third draft:

| Study | Notes to answer | Longest note in words | Statements | Reading level |
|---|---|---|---|---|
| NCT03990571 | 15 → 10 | 53 → 19 | 85 → 74 | 9.4 → 9.8 |
| NCT04089761 | 3 → 3 | 36 → 18 | 56 → 49 | 8.8 → 8.4 |
| NCT06030206 | 7 → 5 | 33 → 18 | 63 → 61 | 8.9 → 9.3 |
| NCT07231380 | 6 → 4 | 35 → 21 | 32 → 30 | 7.6 → 9.4 |

- No false notes on repeats. FDA status is right for the two devices; for the cancer drugs it stays a blank.
- NCT03990571 lost two important facts that its second draft had: a death from heart inflammation and birth control for men. Both have a note.
- Two notes are about the app's own blanks ("Correct the protocol-gap listing"), which says nothing to a person. One statement said "The passages
  do not give how often ...": code finds that now. Times such as "60 min." and "2 hr." are no longer false alarms. The notes here include both.

# The first drafts

GPT-6 Luna finds the passages and writes, GPT-6.1 Sol checks. Read by Claude against the consent form that each study really used; no
person has reviewed them. Costs are those of the LLMs, without the decision model.

| Study | Minutes | Cost | Statements | Serious notes left |
|---|---|---|---|---|
| NCT03990571, two cancer drugs | 8 | $0.79 | 108 | 23 |
| NCT05108805, CAR T cells outside the hospital | 9 | $0.87 | 96 | 29 |
| NCT04089761, migraine device, 12 to 17 years | 6 | $0.48 | 65 | 7 |
| NCT06030206, website on lung transplant | 7 | $0.67 | 84 | 12 |
| NCT07231380, two ways to remove a clot | 5 | $0.33 | 40 | 4 |

NCT04089761 replaced NCT05733221, whose protocol is one big table and is not supported. It was the next device study of the same shuffled list.

## Right

Dose, schedule, visits, study length and numbers of people agree with the real forms where both give them. The payments of NCT06030206 agree to
the dollar. What a protocol does not say (payment, costs, contacts) stayed a blank.

## Wrong in more than one study

1. Remarks about the protocol in the text for patients, such as "The protocol does not say how often this happens": 4 of 5 studies, 18 statements.
2. Blunt words about death ("until ... you die", "whether you die within 24 hours"): 3 of 5.
3. Who gives permission stays an open choice, although the protocol says it: parents in NCT04089761, representatives in NCT07231380.
4. Risks and procedures are too long and repeat themselves in the two cancer studies (38 statements on risks, 48 on procedures).

## Missing without a warning

NCT05108805 sends the reader to the package insert for the chemotherapy. The real form lists those side effects; the draft does not, and no note
says so. The risks of blood draws and biopsies are missing for the same reason: the protocols do not describe them. NCT03990571 has a note on
the biopsy.
