# Hand check of the flagged gold pairs

`flagged.tsv` lists the 44 Gothic words of the scored file (`out/got-non.lemma.full_noisy.cog`, 866 pairs) that have at least one Old Norse answer which the kaikki extract marks as uncertain (>? on the page) or derived (⇒). `scripts/count_gold_flags.py` found them (report: `out/gold_flags.md`).

This is **not a random sample**. It covers every pair of these two kinds, so checking them all gives an exact count, not an estimate. That makes it different from the two 50-word samples, so it lives in its own folder, and `spotcheck.py summarize`, which reads only `out/spotcheck/`, does not count it.

| class | rows | meaning |
|---|---|---|
| only | 26 | every answer is flagged. If they are all wrong, the word has no correct answer |
| extra | 18 | some answers are flagged, and at least one clean answer is left |

The rows are ordered: `only` first, then `extra`, with uncertain rows before derived ones. Four rows were already checked in `out/spotcheck/vivek.tsv` (brunna, gaman, ruma, þiudisko). Their verdicts are copied in and say so in the note.

## Where the notes come from

The check started from a model-written first pass (Claude, 2026-11-18), which has since been deleted. Every verdict was then checked on Wiktionary by hand. Where the hand verdict agreed with the first pass, the note is the first pass's wording, ending "confirmed on Wiktionary 2026-11-18"; the other notes were written during the hand check. Notes marked "(plausible)" are rows that are n only because of the >? rule, although the root looks the same: the team should look at those when it confirms that rule.

## How to check a row

1. Open `https://en.wiktionary.org/wiki/Reconstruction:Proto-Germanic/<proto_germanic>` (some headwords are capitalised, for example `Rūmō`).
2. Judge only the forms in `flagged_forms`. The other answers in the row are clean.
3. Apply the same rules as the 50-word samples:
   - an uncertain link (>?) is **n**;
   - a derived form with a prefix, a suffix or a change of class is **y**, noted "derived";
   - a compound paired with a simple word is **n**;
   - a different word or a different etymology is **n**.
4. In `note`, say why, and for an n say whether it is the "extra" or the "only" kind (the `class` column gives it).

A flag is not a verdict. The extract tags some ordinary inherited words as "reshaped" because Old Norse rebuilt the ending. For example, `nafn` is the usual Old Norse word for "name".
