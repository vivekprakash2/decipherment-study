# Draft verdicts for the Gothic gold check (not a hand check)

These two sheets are a **model-written first pass**, so nobody has to start from a blank sheet. Claude (Opus 5.5) wrote them on 2026-11-16. They do **not** count as the hand check in D6. `scripts/spotcheck.py summarize` reads only `out/spotcheck/*.tsv`, so it never counts this folder. Do not move these files there.

| File | Sample | Draft result |
|---|---|---|
| `common.draft.tsv` | `out/got-common.spotcheck.tsv`: 50 of the 717 relatedness words, with Old Norse, Old English and Proto-Germanic forms | y 45, n 2, ? 3 (4.3% wrong) |
| `lemma866.draft.tsv` | `out/got-non.lemma.spotcheck.tsv`: 50 of all 866 pairs of the scored Old Norse file, 10 of them from the 149 words outside the 717 | y 46, n 4, ? 0 (8.0% wrong) |

The two samples share three words (raihts, unmahts, winds), so together they cover 97 distinct words.

## How the drafts were made

- Rows whose `draft note` starts with "checked on Wiktionary 2026-11-16" were looked up on the Proto-Germanic reconstruction page. There are 14 of them.
- **Every other row was judged from the model's knowledge of Germanic etymology, with no lookup.** Those rows need checking most.
- The rules used are from `scripts/spotcheck.py --help`:
  - y if every listed form comes from the same root;
  - n if a form is a loan, comes from a different root, or is a compound paired with a simple word;
  - ? if the link can't be confirmed.
- Two choices still to be agreed by the team:
  - **prefixed forms** (ga-, ana-, un-) are counted as y, because a prefix isn't a compound;
  - **same root, different part of speech** is counted as y;
  - **a listed form that Wiktionary marks as an uncertain link (>?)** is counted as n. It is not a confirmed cognate, so it shouldn't be gold. ? is kept for cases the checker can't settle.

  If prefixed forms count as n instead, the 717 sample goes above 10%.

## What the draft found

Every n and ? comes from one mechanism. `walk()` in `scripts/build_lemma.py` visits the whole Wiktionary descendants tree, including entries marked as derived (⇒) or uncertain (>?). It then pairs every Gothic form with every Old Norse form in the tree, so a compound on one side ends up paired with a simple word on the other. Examples:
- afar → aurfalr
- aiƕatundi → jór
- peikabagms → pík
- manaseþs → sáð
- gaman → man (an uncertain link)

Separately, ruma is the city of Rome. Lowercasing merges Old Norse *Rúm* (Rome) with *rúm* (room).

## How to use it

1. Check each row on `https://en.wiktionary.org/wiki/Reconstruction:Proto-Germanic/<proto_germanic>`. ⇒ marks a derived form, and >? an uncertain link.
2. Write your answer in `your verdict`, and say why wherever you disagree with the draft.
3. Copy the final verdicts into your own file in `out/spotcheck/` and run `python scripts/spotcheck.py summarize`.
