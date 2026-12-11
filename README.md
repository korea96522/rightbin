# RightBin — 분리배출 판정기

**Put it in the right bin, the first time.**

RightBin answers one question in about fifteen seconds: *where does this thing actually go?*
It is a Korean household-waste sorting judge. Type or search an item (initials work: `ㅍㅌㅂ` → 페트병),
answer two or three questions about its condition, and get a disposition — recycling, general waste,
food waste, a dedicated drop-off, or bulky waste — with the preparation steps in order, the reasons,
and what would change if you prepared it differently.

Built for **Arbiter Hacks V1** — Theme Track, *Rethinking Waste*.

![Verdict](docs/screenshots/03-verdict-clean.png)

---

## The problem it targets

Korea recycles by material, not by item, and the material is not what the label says. A clean
PET bottle is a resource; the same bottle with cooking oil in it contaminates the bale it is
thrown into. Styrofoam is recyclable only when it is clean, and only where the district collects
it. A broken glass jar must be wrapped, not dropped in the bottle bank. The rules exist —
Seoul only standardised 60-odd item rules across its districts in July 2025 — but a person
standing at the bin on a Tuesday night does not have them.

The failure mode is not laziness. It is **one wrong item spoiling a bag**, and no feedback loop:
the sorting centre rejects the bale, and nobody tells the household.

RightBin is the feedback loop, before the bin.

## What the app does

| Screen | What happens |
| --- | --- |
| **Search** | 101 household items, Korean-aware search (finished words, initial consonants, half-typed syllables), corrections for aliases (`스치로폼`, `쓔파`, `펫병`). |
| **Verdict** | Big disposition, the bin, a confidence score, the reasons, a tickable preparation checklist, cautions, and *"이렇게 하면 결과가 달라져요"* — the alternative disposition if you rinse it, remove the label, or it is bigger than 30 cm. |
| **Neighbourhood rules** | Whether your district has a clear-PET bin, a carton bin, styrofoam collection, how bulky waste is reported, and what bag film goes in. Changing one re-judges every screen immediately. |
| **Impact** | Every logged verdict adds diverted mass and an estimated CO₂e saving, with a 7-day chart, route distribution, streak, and a yearly projection at the current pace. |
| **Basis & limits** | The exact rule order, the sources, the carbon factors with a `문헌`/`추정` tag per material, and what the tool deliberately does not do. |

### It is a judge, not a lookup table

![Dirty bottle](docs/screenshots/04-verdict-dirty.png)

A dictionary would say "페트병 → 재활용". RightBin says:

* **Contamination** — soil-sensitive materials fall to general waste when heavily soiled; strict-clean
  materials (styrofoam, foil) fall at the first sign of food.
* **Breakage** — broken glass changes route *and* procedure (wrap, label, general waste), because the
  collector's safety is part of the rule.
* **Size** — furniture over 30 cm becomes bulky waste with the reporting procedure; under 30 cm it can
  go in the bag.
* **Local availability** — no carton bin in your district means the paper stream, not an apology.

Every branch records a reason, and the judge computes the counterfactual for each unanswered or
"worse" answer, so the user sees the delta instead of a verdict they have to trust.

<p align="center">
  <img src="docs/screenshots/05-styrofoam.png" width="49%" alt="Styrofoam: clean is recycling, food-stained is general waste" />
  <img src="docs/screenshots/06-bulky.png" width="49%" alt="A sofa over 30cm becomes bulky waste with reporting steps" />
</p>

## Architecture

```
data/items.json      101 products   → name, aliases, profile, weight
data/profiles.json    33 profiles   → route, bin, steps, cautions, questions, sensitivities
data/factors.json     carbon factors, each tagged 문헌 (literature) or 추정 (estimate)
data/rules.json       the Seoul standard pack + the override fields a household can set
        │
rightbin/hangul.py    jamo decomposition → 초성 and half-typed search
rightbin/engine.py    Catalog (load, search, related) + Judge (pure function)
rightbin/store.py     SQLite ledger + settings (per-request connections, no ORM)
rightbin/app.py       Flask: 1 HTML shell + 12 JSON endpoints
static/ templates/    no framework, no build step, no CDN
```

The judge is a pure function: `(item, answers, overrides) → Verdict`. Persistence and HTTP are
outside it, which is why the rule tests need no fixtures and the whole data set is testable in
milliseconds.

```python
JUDGE.judge("pet-water", {"q_soiled": "heavy"})
# route GENERAL, bin 종량제 봉투, confidence 0.76,
# reasons [..., "오염이 심한 재질은 선별장에서 재활용되지 않아 종량제로 배출합니다."],
# alternatives [{"if": "깨끗하면", "route": "RECYCLE", "changed": True}]
```

### Korean search without a search engine

Korean input arrives in three shapes: `페트병`, `ㅍㅌㅂ`, and `ㅍㅔㅌ` (still composing). The search
decomposes both query and candidates into jamo and matches at the jamo level, with a position
penalty so a hit on the first word outranks the same hit buried in a longer name. No stemming
library, no index server; 101 items are scanned per keystroke in under a millisecond.

## Running it

```bash
pip install -r requirements.txt
python run.py            # http://127.0.0.1:5057
```

Docker:

```bash
docker build -t rightbin .
docker run -p 5057:5057 rightbin
```

Optional demo history (synthetic timestamps, real verdicts):

```bash
RIGHTBIN_DB=var/demo.db python3 scripts/seed_demo.py var/demo.db
RIGHTBIN_DB=var/demo.db python run.py
```

### API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/search?q=` | Korean-aware item search |
| GET | `/api/item/<id>?answers={json}` | Item + verdict + questions |
| POST | `/api/judge` | Judge without logging |
| POST | `/api/log` | Record a verdict, return updated stats |
| GET | `/api/stats` | Totals, 7-day series, route split, streak, projection |
| GET/PUT | `/api/settings` | Neighbourhood overrides |
| GET | `/api/related/<id>` | Same-profile neighbours |
| GET | `/api/factors` | Carbon factors with their basis |

### Tests

```bash
pip install -r requirements-dev.txt
python3 -m pytest -q      # 45 passed
```

The suite covers data integrity (every item → profile → factor → question exists), each rule
branch, override behaviour, counterfactual generation, impact bounds, the search modes, and the
HTTP contract (404s, validation, settings round-trip).

## Honesty about numbers

Impact is an estimate and the app says so on screen. Three carbon factors come from a published
Korean packaging-recycling analysis (aluminium 9.2, PET 1.2, glass 0.3 kgCO₂e per kg); the rest are
conservative estimates and are tagged `추정` wherever they appear, including in the factors table.
Recovery rates are capped at 90% (recycling 85%, drop-off 70%).

The rule base is grounded in the Seoul standard (2025-07) and the Ministry of Environment
guideline. District ordinances differ and are not queried live: the app exposes the few
differences that change the answer as explicit settings, and says on the basis page that it is a
reference, not an authority.

## What is next

1. District ordinance ingestion (the Seoul standard covers 60 items; the rest are PDFs).
2. A barcode scan that maps a product to its packaging material, with the same judge behind it.
3. A household export: "you sent 3.1 kg to general waste this month that could have been recycled,
   here are the five items responsible."
4. Multi-household mode for apartment buildings, where the building manager sees the rejection
   reasons instead of the residents.

## AI usage

AI coding assistants were used to build this project, and the submission says so. The judgement
logic itself is deterministic, rule-based, and unit-tested; no model runs at request time, and the
app makes zero external API calls. Prose and code were reviewed for correctness against the cited
sources.

## License

MIT — see [LICENSE](LICENSE).
