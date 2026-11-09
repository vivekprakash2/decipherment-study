# finnish-control

The unrelated-language control for the relatedness axis of the CS 7650 Group 23 decipherment study. The proposal uses Finnish as a language that is not related to Gothic: confident Finnish cognates for Gothic would mean the method finds structure that does not exist.

Finnish has no cognates with Gothic, so there is no gold. `scripts/build_control.py` pairs each of the 717 Gothic words of the relatedness files with a random Finnish word (one pairing per seed, same 717 Finnish words) and the file is scored like any other. The expected accuracy is the chance floor (A@10 about 0.014).

## Run it

```bash
# raw/ (gitignored) holds UD_Finnish-TDT at commit bfaae137 (CC BY-SA 4.0, 16.6 MB of .conllu) and raw/loans/ (Wiktionary category lists, CC BY-SA)
python3 -I scripts/build_control.py
```

Standard library only. Output in `out/`: `got-fin.control.seed{1,2,3}.cog` (header `got` and `fin`, usable with `--lost got --known fin`), `finnish_words.txt`, `control_manifest.json`.

## Rules

- Finnish words: lemmas of nouns, verbs and adjectives of UD Finnish-TDT, at least 3 letters, alphabetic, most frequent first.
- No Germanic loans: every lemma listed in the Wiktionary categories "Finnish terms derived from" Proto-Germanic, Old Norse, Germanic languages or Swedish (4,413 titles) is removed (862 candidates were dropped). The lists are fetched from the Wiktionary API.
- The Gothic words are the first column of `gothic-dataset/out/got-pgmc.common.single.pairs_only.cog`.

## Sources

UD Finnish-TDT (CC BY-SA 4.0, pinned to commit bfaae13719f249573d940edda6a0d7aa8eec620f): https://github.com/UniversalDependencies/UD_Finnish-TDT. Wiktionary category data (CC BY-SA). The 4.7 GB kaikki.org Finnish extract was not used.
