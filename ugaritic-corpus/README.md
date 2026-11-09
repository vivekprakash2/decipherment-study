# ugaritic-corpus

Running Ugaritic text for the segmentation axis of the CS 7650 Group 23 decipherment study, matched to the Ugaritic words of the Snyder et al. (2010) cognate file.

Source: Copenhagen Ugaritic Corpus (CACCHT), via the Hugging Face mirror https://huggingface.co/datasets/AlexWalhai/CUC (`data/cuc.parquet`, 574,013 bytes, SHA-256 77100700b4179edadab48202a0d572463b267fda65566b73b66098182140844c). Licence CC BY-NC 4.0 (checked on GitHub DT-UCPH/cuc, in its README and on the Hugging Face card). Cite the corpus (DOI 10.5281/zenodo.10695308). `raw/` is gitignored.

## Run it (needs pyarrow)

```bash
python3 -I scripts/match_cuc.py     # how well the corpus matches the cognate file; writes out/match_report.md
python3 -I scripts/build_text.py    # the running-text dataset: out/uga_text.jsonl and out/uga_text.known.txt
```

The corpus transliteration (ḥ, š, ʿ and so on) is converted to the 30-symbol ASCII transliteration of the cognate file. 23 symbols are the same or obvious; the other seven were assigned by trying all 5,040 permutations and keeping the one that matches the most word types, so the rare letters are not pinned down.

## What it holds

7,465 lines in 334 tablet columns, 27,060 words (1,962 with an unreadable sign, written `#`). A word is scored if its converted form is a word of the cognate file with Hebrew cognates and has at least 2 letters: 11,409 tokens, 1,176 word types. One-letter words stay in the text but are not scored, because many are fragments of damaged text. The known pool is the 2,767 Hebrew gold cognates (noiseless, like the Gothic files).

The text dataset is read by `harness/text.py` in the harness repo, which removes word boundaries (the whitespace ratio of Luo et al. 2021) and optionally line breaks.
