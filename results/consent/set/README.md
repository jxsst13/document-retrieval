# The development half, 31 December 2026

Second drafts of the same five studies, after general changes to the rules. The files here are the second drafts; the first drafts are in the
git history, and what was wrong with them is below. The other half of the test set has not been read or drafted.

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
- These are the studies that the rules were changed on, so the numbers do not show how the rules do on new protocols. The other half will.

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
