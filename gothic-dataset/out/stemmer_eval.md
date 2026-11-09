# Stemmer check

## Gothic: 589 noun and adjective lemmas checked (620 had at least 3 attested forms, 31 left out because their forms share fewer than 3 letters)

| result | lemmas | share |
|---|---|---|
| exact | 453 | 76.9% |
| too long | 83 | 14.1% |
| too short | 53 | 9.0% |
| other | 0 | 0.0% |

What went wrong:

- too short, the ending we removed that should have stayed: -ei (28), -a (12), -s (4), -an (3), -us (2), -is (2), -on (1), -eis (1)
- too long, the ending we left on that should have been removed: -þs (24), -o (7), -fs (6), -þ (5), -ar (4), -aulus (2), -es (2), -ilus (1), -ns (1), -t (1)

Examples (lemma, rule stem, shared prefix of all forms):

- too long: aggilus -> aggil (forms share agg), airizans -> airizan (forms share airiza), aket -> aket (forms share ake), aljakuns -> aljakun (forms share aljak), apaustaulus -> apaustaul (forms share apaust)
- too short: agis -> agi (forms share agis), ainfalþei -> ainfalþ (forms share ainfalþei), airus -> air (forms share airu), aiþei -> aiþ (forms share aiþei), akran -> akr (forms share akran)
- other: 

## Old Norse: 282 noun and adjective lemmas checked (462 had at least 3 attested forms, 180 left out because their forms share fewer than 3 letters)

| result | lemmas | share |
|---|---|---|
| exact | 227 | 80.5% |
| too long | 42 | 14.9% |
| too short | 13 | 4.6% |
| other | 0 | 0.0% |

What went wrong:

- too short, the ending we removed that should have stayed: -r (7), -l (2), -ill (1), -s (1), -a (1), -ja (1)
- too long, the ending we left on that should have been removed: -inn (5), -ir (5), -ðr (4), -ugr (3), -urr (3), -dr (3), -ann (2), -gr (2), -ða (2), -ull (2)

Examples (lemma, rule stem, shared prefix of all forms):

- too long: aptann -> aptan (forms share apt), aptrganga -> aptrgang (forms share aptrg), benda -> bend (forms share ben), birgr -> birg (forms share bir), blóðugr -> blóðug (forms share blóð)
- too short: angr -> ang (forms share angr), gler -> gle (forms share gler), gull -> gul (forms share gull), gyrðill -> gyrð (forms share gyrðil), hreiðr -> hreið (forms share hreiðr)
- other: 

## Baseline: no stemming

- Gothic: exact 17.8%
- Old Norse: exact 25.9%
