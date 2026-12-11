# Devpost submission copy — RightBin

**Track:** Theme — Rethinking Waste
**Team:** solo (@korea96522)
**Repo:** https://github.com/korea96522/rightbin *(push pending)*
**Demo video:** `docs/demo.mp4` (2:26, YouTube upload pending)

---

## Elevator pitch

RightBin tells you where a thing actually goes — not what the recycling symbol claims.
Search an item (초성 works: `ㅍㅌㅂ` → 페트병), answer two questions about its condition, and get the
bin, the preparation steps, the reason, and what would change if you prepared it differently.

## Inspiration

Korea recycles by material, not by product, and the material is often not what the label says.
A clean PET bottle is a resource. The same bottle with cooking oil in it contaminates the bale it
is thrown into. Styrofoam is recyclable only when it is clean — and only in districts that collect
it. A broken glass jar must be wrapped, not dropped into the bottle bank.

Seoul only published a standard set of rules for 60-odd items across its districts in July 2025.
That tells you how bad the fragmentation was. At the bin, at night, nobody has the rules. The
failure is silent: the sorting centre rejects the bag, and the household never hears about it.
RightBin is the feedback loop, before the bin.

## What it does

* **Search** — 101 household items with Korean-aware search: finished words, initial consonants,
  and half-typed syllables all find the same product. Aliases cover the spellings people actually
  type (`스치로폼`, `쓔파`).
* **Judge** — a disposition (재활용 / 종량제 / 음식물류 / 전용 수거함 / 대형폐기물), the exact bin,
  a confidence score, the reasons, and a tickable preparation checklist.
* **Explain the delta** — for every answer that made things worse, it computes the counterfactual:
  "깨끗하면 → 재활용", "라벨을 떼면 → 배출처는 같지만 선별 정확도가 올라갑니다", "30cm 이상이면 →
  대형폐기물".
* **Our district rules** — clear-PET bin, carton bin, styrofoam collection, bulky-waste channel, film
  bag type. Toggle one, and every open verdict is re-judged, with a note saying which rule applied.
* **Impact ledger** — each logged verdict adds diverted mass and an estimated CO₂e saving, with a
  7-day chart, route split, streak, and a yearly projection at the current pace.
* **Basis & limits** — rule order, sources, carbon factors tagged 문헌 (literature) / 추정 (estimate),
  and an explicit list of what the app refuses to do.

## Theme track: the waste problem, and how I would measure it

**Problem targeted:** contamination of the recyclable stream at the household level — the single
wrong item that downgrades an entire bag and, with it, every correctly sorted item in that bag.
The lever is the *decision* at the bin, which currently has no feedback loop.

**Measurement plan.** RightBin logs every verdict, so the effect is measurable without extra
instrumentation:

1. **Leading indicator** — of the items judged that are recyclable *when prepared correctly*, what
   share lands on 재활용 after the user answers the questions (i.e. how often preparation, not
   material, decided the outcome). A rising share means the tool is teaching the preparation step.
2. **Behaviour** — repeat use and checklist completion per verdict (did the user actually tick the
   rinse/label steps they were shown).
3. **Outcome, 4-week pilot with one district office** — (a) rejected bags per 100 collected,
   reported by the sorting centre; (b) general-waste bags purchased per household; (c) mass of
   recyclables collected by material. Pilot cohort vs. matched control buildings.
   **Target: −20% rejected bags, +15% clean PET by volume, no increase in total waste.**
4. **Counter-check** — the share of verdicts that fall back to 종량제 because of contamination is
   expected to *fall* over the pilot; if it rises, the tool is being used as a lookup, not learned.

## How I built it

Python 3.12 + Flask + SQLite, with a no-build vanilla JS front end. The core is a **pure judge
function**: `(item, answers, overrides) → Verdict`. Items point at one of 33 material profiles;
profiles carry the handling procedure and their sensitivities (soil, breakage, size); answers refine
the outcome in a fixed, documented order (contamination → breakage → size → district availability).
Every refinement records a reason, and the counterfactuals are computed by re-running the same
function with one answer flipped — so the explanation cannot drift from the verdict.

Korean search is implemented by decomposing text into jamo and matching at the jamo level, with a
word-position penalty so a hit on the first word beats the same hit buried in a longer name.

The UI is server-rendered once and hydrated by hash routing; the verdict updates through the JSON
API. No external API calls, no model at request time, no CDN: the app runs offline on a laptop and
in a 3 MB Docker image.

## Challenges

* **Encoding judgement, not data.** A dictionary is easy and useless. The hard part was deciding
  which conditions may change the *destination* (contamination, breakage, size) versus which only
  change the *preparation* (label removal) — and then making the UI say that difference honestly.
* **Korean input, three shapes at once.** `ㅍㅌㅂ` and `ㅍㅔㅌ` must both find 페트병 without a search
  server, and without matching half the catalog.
* **Numbers that do not oversell.** Household-level CO₂e is genuinely tiny (a PET bottle is ~0.02 g).
  The design choice was to show the small true number, tag estimates, and let the ledger accumulate
  instead of inventing a flattering multiplier.

## Accomplishments

* 101 items / 33 profiles / 45 tests, all deterministic, no fixtures.
* A verdict that explains itself and its counterfactual in the same breath.
* District rules that actually change the answer, with the applied rule shown, not hidden.
* A 2:26 demo that runs the real app end to end — recorded, not mocked.

## What I learned

The interesting part of recycling guidance is not the list of items; it is the *conditional*. People
do not need to know that styrofoam is recyclable — they need to know that *their* styrofoam, with
food on it, in *their* district, is not.

## What's next

1. Ordinance ingestion for the remaining districts (the Seoul standard covers 60 items; the rest are
   PDFs).
2. Barcode scan → packaging material, with the same judge behind it.
3. A household export: "3.1 kg of this month's general waste could have been recycled — here are the
   five items responsible."
4. Building-level mode, where the manager sees rejection reasons instead of residents.

## Built with

`python` · `flask` · `sqlite` · `javascript` · `css` · `playwright` (demo recording) · `ffmpeg`

## Try it

```bash
pip install -r requirements.txt
python run.py          # http://127.0.0.1:5057
python3 -m pytest -q   # 45 passed
```

## AI usage

AI coding assistants were used to build this project, as the rules allow and the submission
discloses. The judgement logic is deterministic, rule-based and unit-tested; there is no model in the
request path and no external API call. Every rule was checked against the cited sources, and the
limits are stated in the app itself.

---

## 한국어 요약 (제출문에는 넣지 않음, 참고용)

- **무엇**: 집 앞 분리배출 판정기. 품목 + 상태(오염·파손·크기) + 우리 동네 수거함 유무를 넣으면
  배출처·준비 순서·이유·대안을 15초 안에 계산한다.
- **왜**: 잘못 버린 한 품목이 봉투 전체를 오염시키는데, 가정에는 피드백이 없다. 서울시가 2025년 7월에야
  60여 개 품목 기준을 통일했다는 사실이 파편화의 크기를 보여준다.
- **특징**: 규칙 기반(모델 추론 없음), 101개 품목·33개 재질 프로파일, 초성 검색, 지역 규칙 반영,
  판정마다 근거와 반대사실(대안) 제시, 탄소 계수 문헌/추정 구분, 테스트 45개.
- **측정**: 재활용 가능 품목이 준비 후 재활용으로 판정되는 비율 / 체크리스트 완료율 / 4주 파일럿에서
  선별장 반송 봉투 비율(−20% 목표)과 재활용 수거량(+15% 목표).
