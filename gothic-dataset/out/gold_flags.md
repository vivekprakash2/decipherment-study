# Gold pairs resting on uncertain or derived Wiktionary entries

Made by `scripts/count_gold_flags.py` from `raw/kaikki-ProtoGermanic.jsonl` and the UD corpus, over the scored file `out/got-non.lemma.full_noisy.cog`. A flag is not a verdict: see the script docstring for what each flag means and what the extract cannot show ("(in X)" compounds, untagged derived lines), which only the hand-checked samples cover.

- Gothic words scored: 866. Rebuilt from the extract: 866; answers identical to the scored file: 866.

| pair | count | meaning |
|---|---|---|
| clean | 744 (85.9%) | no answer flagged, Gothic word not flagged |
| extra | 18 (2.1%) | some answers flagged, a clean answer left: uncertain 2, derived 17 |
| only | 26 (3.0%) | every answer flagged: uncertain 10 (of which all-uncertain 10), derived 17 |
| gothic_only | 78 (9.0%) | answers clean, the Gothic word itself derived (a prefixed form is accepted under the rules) |

- Gothic word flagged derived (any class): 86 (9.9%).
- Answers taken from more than one Proto-Germanic tree: 12 (1.4%) (merging can bring in a wrong form; fairƕus was fine).
- Under the hand-check rules an uncertain answer is n, so the uncertain counts are a floor on the error from this source. Derived counts need judgment: prefixes and suffixes are y, compounds are n.

## Against the hand-checked rows

Rows of `out/spotcheck/*.tsv` that are in the scored file, with the hand verdict and the flags the extract gives.

| Gothic word | verdict | class | answers [flags] | Gothic flags |
|---|---|---|---|---|
| aftana | y | clean | aptan | - |
| aigan | y | clean | eiga|eigna | - |
| aljanon | y | clean | elna | - |
| alþeis | y | clean | aldinn | - |
| anaqal | y | gothic_only | kvǫl | derived |
| anaþiwan | y | clean | þjá|þéa | - |
| bagms | y | clean | baðmr | - |
| blotan | y | clean | blóta | - |
| broþar | y | clean | bróðir | - |
| brunna | y | only | brunnr[derived]|bruðr[derived] | - |
| dragkjan | y | clean | drekkja|drenkja | - |
| fairƕus | y | clean | fjǫr|fjǫrr | - |
| gaman | n | extra | gaman|gems|man[uncertain] | - |
| garedaba | y | gothic_only | ráð | derived |
| gasinþa | y | clean | sinni | - |
| gaskeirjan | y | clean | skíra | - |
| gawadjon | y | gothic_only | veðja | derived |
| gawaurdi | y | clean | yrði | - |
| gawigan | y | clean | vega | - |
| hafjan | y | clean | hefja | - |
| hairto | y | clean | hjarta | - |
| hausjan | y | clean | heyra | - |
| ibuks | y | clean | afigr|ǫfigr|ǫfugr | - |
| laikan | y | clean | leika | - |
| lustus | y | clean | losti | - |
| magus | y | clean | mǫgr | - |
| manaseþs | n | clean | sáð|sæði | - |
| mitan | y | clean | meta | - |
| muns | y | clean | munr | - |
| neþla | y | clean | nál | - |
| niutan | y | clean | njóta | - |
| qius | y | clean | kvikr|kykr | - |
| raihts | y | clean | réttr | - |
| ruma | n | extra | rúm|rúmaborg[derived] | - |
| sama | y | clean | samr | - |
| sidus | y | clean | siðr | - |
| sitan | y | clean | sitja | - |
| spinnan | y | clean | spinna | - |
| straujan | y | clean | strá | - |
| swein | y | clean | svín | - |
| swiltan | y | clean | svelta | - |
| taujan | y | clean | tjá|tjóa|týja|tœja|tǿja | - |
| unmahts | y | clean | ómáttr|úmáttr | - |
| utana | y | clean | útan | - |
| weinagards | y | clean | víngarðr | - |
| wiljan | y | clean | vilja | - |
| winds | y | clean | vindr | - |
| þiudisko | y | extra | þýskr|þýzkr|þýðerskr[derived]|þýðeskr[derived]|þýðiskr|þýðskr|þýðverskr[derived] | - |
| þugkjan | y | clean | þykkja | - |
| ƕassaba | y | gothic_only | hvass | derived |

- Hand n rows flagged by the extract: 2 of 3 (missed: manaseþs).
