# Hand check of the flagged gold pairs: result (2026-11-18)

Vivek checked every row of `flagged.tsv` on Wiktionary. That covers all 44 pairs of the scored file (`out/got-non.lemma.full_noisy.cog`, 866 pairs) that have an Old Norse answer the kaikki extract marks as uncertain or derived. Because every pair of these kinds was checked, the counts below are exact, not estimates.

- **Wrong (n): 19 of the 866 scored pairs (2.2%).** Right (y): 25, mostly derived forms with a suffix, a prefix or a change of class.
- No row was left unsure (?).

| cause | n | rows |
|---|---|---|
| uncertain link (>? or ⇒? on the page) | 12 | airis, anasilan, atta, gadrausjan, gahait, hramjan, marzjan, smakka, unwerjan, woþeis, gaman, misso |
| compound paired with a word that does not match it | 6 | afar (aurfalr), siukei (barnsýki…), heiwafrauja (hýbýli), fotubaurd (Gothic compound), razn (rannsaka), ruma (Rúmaborg) |
| error in Wiktionary itself | 1 | uhtwo: óttask means "to fear" (Cleasby & Vigfusson), so it belongs with ótti, not ótta |

| kind | n | meaning |
|---|---|---|
| only | 14 | no correct answer left, so the word cannot be scored fairly: the 10 uncertain "only" rows, afar, siukei, heiwafrauja, fotubaurd |
| extra | 5 | a correct answer remains, so the word is scored a little too generously: gaman, misso, razn, ruma, uhtwo |

## Notes

- Two uncertain rows, **airis** (áðr) and **gahait** (heit), look like real cognates. Wiktionary's doubt is about the exact formation, not the root. They are n only because of the rule that an uncertain link counts as n; their notes say "(plausible)". Relaxing that rule would make 17 wrong (2.0%).
- **What this check cannot see.** The extract drops "(in X)" compounds and some derived marks. One such error, manaseþs, turned up in the random 50-word sample (`out/spotcheck/`, 3 of 50 wrong), so the true error rate is somewhat above 2.2%. The random sample is the evidence for that part.
- **seiþus** and **auhns** were flagged by the script but are plain descendants. Their forms sit under an empty grouping node, or are spelling variants.
- Rows where the hand verdict matched the model-written first pass (since deleted) carry its note, ending "confirmed on Wiktionary 2026-11-18". The other rows have notes from the hand check.
