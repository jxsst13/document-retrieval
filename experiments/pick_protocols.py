"""Picks public studies to test the consent form on, by chance and not by hand.

    uv run experiments/pick_protocols.py /tmp/protocols > data/consent-forms/test-set.json

ClinicalTrials.gov holds studies that posted both the protocol and the consent form they really used. For each of five kinds of treatment, the first
two studies of a shuffled list that meet the needs below are taken. One goes to the development half, the other to the untouched half.
The PDFs are saved in the folder that is given. This script looks only at sizes, dates, page counts and whether the text can be read.
"""
import json
import random
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pypdfium2 as pdfium

SEED, PAGES, SINCE = 2026, (15, 110), "2019-02-01"          # consent forms have a key information section since January 2019
KINDS = {"drug": "DRUG", "vaccine or other biological": "BIOLOGICAL", "device": "DEVICE", "radiation or surgery": "(RADIATION OR PROCEDURE)", "behavioral": "BEHAVIORAL"}
KNOWN = {"NCT04025554", "NCT04468074", "NCT05524402", "NCT04973696", "NCT05006703", "NCT05035082"}        # already used while building


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=60).read()


def studies(kind):
    where = ("AREA[LargeDocHasICF]true AND AREA[LargeDocHasProtocol]true AND AREA[StudyType]INTERVENTIONAL AND AREA[EnrollmentCount]RANGE[20,MAX] AND "
             f"AREA[LocationCountry]\"United States\" AND AREA[InterventionType]{kind} AND AREA[StartDate]RANGE[2019-06-01,MAX]")
    out, page = [], ""
    while page is not None and len(out) < 3000:
        reply = json.loads(get("https://clinicaltrials.gov/api/v2/studies?" + urllib.parse.urlencode({"filter.advanced": where, "pageSize": 1000} | ({"pageToken": page} if page else {}))))
        out, page = out + reply["studies"], reply.get("nextPageToken")
    return sorted(out, key=lambda s: s["protocolSection"]["identificationModule"]["nctId"])


def files(study):
    """The one protocol and the one consent form, as separate files. Several consent forms would mean several groups."""
    docs = study["documentSection"]["largeDocumentModule"]["largeDocs"]
    protocol, consent = [d for d in docs if d["hasProtocol"] and not d["hasIcf"]], [d for d in docs if d["hasIcf"]]
    good = len(protocol) == len(consent) == 1 and not consent[0]["hasProtocol"] and consent[0]["date"] >= SINCE and protocol[0]["size"] < 8e6
    return (protocol[0], consent[0]) if good else None


def read(nct, name, folder):
    path = folder / f"{nct}-{name}"
    if not path.exists():
        path.write_bytes(get(f"https://cdn.clinicaltrials.gov/large-docs/{nct[-2:]}/{nct}/{name}"))
    pdf = pdfium.PdfDocument(path)
    return len(pdf), "\n".join(p.get_textpage().get_text_bounded() for p in pdf)


def readable(pages, text):
    return len(text) > 1000 * pages and len(re.findall(r"\b(the|and|will|of|to)\b", text)) > len(text.split()) / 12


def main():
    folder, chance, sponsors, out = Path(sys.argv[1]), random.Random(SEED), set(), []
    folder.mkdir(parents=True, exist_ok=True)
    for kind, query in KINDS.items():
        rows, found = studies(query), []
        chance.shuffle(rows)
        for s in rows:
            p = s["protocolSection"]
            nct, sponsor = p["identificationModule"]["nctId"], p["sponsorCollaboratorsModule"]["leadSponsor"]["name"]
            types = {i["type"] for i in p["armsInterventionsModule"]["interventions"]}
            if nct in KNOWN or sponsor in sponsors or not (pair := files(s)) or kind == "drug" and types != {"DRUG"} or kind == "behavioral" and types != {"BEHAVIORAL"}:
                continue
            (pages, text), (form_pages, form_text) = (read(nct, d["filename"], folder) for d in pair)
            if not (PAGES[0] <= pages <= PAGES[1] and readable(pages, text) and readable(form_pages, form_text)):
                print("left out", kind, nct, pages, form_pages, file=sys.stderr)
                continue
            design, who = p.get("designModule", {}), p["eligibilityModule"]
            found.append({"nct": nct, "kind": kind, "title": p["identificationModule"]["briefTitle"], "sponsor": sponsor, "phase": design.get("phases", []),
                          "allocation": design.get("designInfo", {}).get("allocation"), "people": design["enrollmentInfo"]["count"],
                          "ages": who.get("stdAges", []), "healthy_volunteers": who.get("healthyVolunteers"), "protocol": pair[0]["filename"], "protocol_pages": pages,
                          "consent": pair[1]["filename"], "consent_pages": form_pages, "consent_date": pair[1]["date"]})
            sponsors.add(sponsor)
            if len(found) == 2:
                break
        chance.shuffle(found)
        out += [f | {"half": half} for f, half in zip(found, ("development", "untouched"))]
        print(kind, len(rows), "studies", file=sys.stderr)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
