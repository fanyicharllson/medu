# Corpus: the exam test data (Part 1)

Two files. They are the test data for the whole compiler, and we hand them in with the report.

| File | What it holds |
|---|---|
| `lexicon.csv` | 88 words from the dictionary, plus 18 rows **TO FILL** for exam topics the dictionary does not have yet |
| `sentences.csv` | 35 correct sentences (S01–S35) and 13 wrong ones (E01–E13), each wrong one labelled with its mistake |

## Rydell: what to check

The sentences and meanings are **drafts** built from the dictionary and from Medumba fieldwork recordings. Only a speaker can confirm them.

1. **`lexicon.csv`**
   - Fix any wrong meaning or tone mark in the `english` column.
   - Fill in the `word` column of each `TO FILL` row (hello, buy, market, school, teacher…).
   - Change `status` to `checked` on every row you confirm.
2. **`sentences.csv`**
   - For each correct sentence (S..), is it real Medumba, and is the English right?
   - If not, write the right sentence in `medumba` and the right meaning in `english`.
   - For each wrong sentence (E..), is it really wrong for the reason given in `note`?
3. **Words used to check agreement.** The class forms of "my" and "this/these" come from the Apertium grammar tags and still need a speaker to confirm them:
   - "my": `yɑm` (class 1), `ɑm` (class 3), `sɑm` (class 5)
   - "this/these": `yə̂n` (class 1), `sə̂n` (class 5), `mə̂n` (class 4), `cə̂n` (class 6)

   They are listed in `data/languages/medumba/grammar.json`. Tell Charllson about any mistake.

Open the files in Excel or LibreOffice and save as **CSV UTF-8**, so the tone marks are kept.

## Run the corpus

```
python -m medu corpus            # every sentence: expected result vs Medu's result
python -m medu stats corpus/sentences.csv
python -m pytest tests/test_exam.py
```

`tools/make_exam_lexicon.py` rebuilds `lexicon.csv` from the dictionary. It overwrites the file, so don't run it after Rydell's edits.
