# Medu: final exam tasks (CS4110, Fall 2026)

The exam asks for a mini-compiler for one Cameroonian language. Ours is **Medu, for Medumba**.
The exam has 6 parts. Each of us leads one role and presents it in **3 minutes**.

| Exam role | Who | Parts | Marks |
|---|---|---|---|
| Student 1: Linguist and corpus | **Rydell** | Part 1 | 8 |
| Student 2: Automata and lexer | **Adrien** | Parts 2 and 3 | 22 |
| Student 3: Grammar and parser | **Charllson** | Part 4 | 20 |
| Student 4: Semantics, testing and demo | **Joy** | Parts 5 and 6 | 20 |

**Who does the work:**
- The code is written by Charllson.
- The report is put together by Adrien.
- Rydell gives the language knowledge and checks it.
- Joy tests everything and prepares the demo.

Each person still **presents** their own role in the table above.

What we hand in at the end of week 2:
- the report (PDF, 30 pages or fewer)
- this GitHub link
- the corpus files

---

## Rydell: Linguist and corpus (Part 1)

You speak Medumba, so you are the one who makes sure our words and sentences are **real Medumba**.

1. **Language profile.** About one page, in simple notes; Adrien turns it into report text.
   - Where Medumba is spoken (town, department, region) and roughly how many speakers.
   - Language family (Grassfields Bantu, Bamileke group).
   - The special letters (ə, ɛ, ʉ, ɑ, ɔ, ŋ) and the tone marks (à, á, â, ǎ).
   - Word order. For example `mə jʉ` = "I ate": who, then the action.
   - How plurals are made, and the noun classes, if you know them.
   - How to say **not**, how to ask a **question**, how to say **past / future / -ing**.
2. **Lexicon check** (`corpus/lexicon.csv`, at least 80 words).
   - Charllson generates a first version from our dictionary.
   - You fix wrong meanings and wrong tone marks, and add missing words.
   - It must cover: **greetings, family, market, numbers, food, transport, school**.
3. **Corpus** (`corpus/sentences.csv`, at least 40 sentences, each with its English meaning).
   - **30 correct sentences**, a mix of:
     - statements
     - negations
     - questions
     - possessives ("my mother")
     - sentences with numbers ("two goats")
     - sentences with adjectives
   - **10 wrong sentences**, each labelled with its mistake:
     - spelling mistake
     - wrong word order
     - agreement mistake (e.g. a plural word with a singular word)
4. **Native-speaker attestation.**
   - A short signed statement for the report: "I, Rydell …, speak Medumba and I checked the lexicon and the corpus."
5. **Presentation (3 min):** the language and the corpus.

## Adrien: Automata and lexer (Parts 2 and 3), and the report

You lead the **report** and the **theory of the lexer**.
Charllson's tools generate the tables and diagrams; you explain them.

1. **Part 2, automata (12 marks)**
   - The input alphabet Σ: letters, special letters, tone marks, digits, punctuation.
   - Regular expressions for each token class:
     - words, with and without tones
     - syllables, e.g. `(C)(C)V(N)`
     - numbers
     - punctuation
     - the "not" and question words
   - For **3 token classes**:
     - an NFA by Thompson's construction
     - then a DFA by subset construction
     - then the minimised DFA
     - with diagrams and tables
     - and a trace on 3 words (one rejected)
   - The **pumping lemma** argument: why Medumba needs a grammar and not just regular expressions.
2. **Part 3, lexer (10 marks)**
   - Explain the lexer code and show its outputs: the token table, the error messages, the statistics.
3. **The report**, 30 pages maximum:
   - put all sections together
   - lexicon and corpus as appendices
   - Rydell's attestation
   - the screenshots from Joy
   - a "who did what" section
4. **Presentation (3 min):** automata and lexer.

## Charllson: Grammar and parser (Part 4), and all the code

1. **Code**
   - DFA-based lexer, token table, syllable checks and corpus statistics.
   - Parser:
     - possessives and numbers
     - parse trees
     - panic-mode recovery
     - accept/reject for every sentence
   - Agreement checks (Part 5).
   - Word-by-word gloss and translation.
   - An automated test that runs the whole corpus against the expected labels.
2. **Part 4 theory (20 marks)**
   - The BNF grammar.
   - Leftmost derivations and parse trees for 3 sentences.
   - Whether the grammar is ambiguous.
   - The LL(1) preparation:
     - remove left recursion
     - left factoring
     - FIRST and FOLLOW sets
     - the LL(1) table
   - LR(0) items and the SLR(1) table for the noun phrase.
3. **Presentation (3 min):** grammar and parser.

## Joy: Semantics, testing and demo (Parts 5 and 6)

You check that the compiler **really works** and you run the **live demo**.

1. **Test the corpus**
   - Run the corpus check (`medu corpus`, coming soon). Every sentence must get the result it is labelled with.
   - When one does not, open a GitHub issue with:
     - the sentence
     - what Medu said
     - what it should say
2. **Screenshots for the report**
   - an accepted sentence
   - a rejected sentence
   - the token table
   - a parse tree
   - an agreement error
   - the test results
3. **Statistics**
   - Put the token statistics table in the report:
     - how often each token class appears
     - the most frequent words
     - the share of words with tone marks
4. **"What makes Medumba hard"**
   - Half a page, written with Rydell.
   - Topics: tones, noun classes, dialects, people spelling words differently.
5. **Prepare the demo**
   - The examiners will type their own sentences.
   - Write 15 sentences they might try, test them, and tell Charllson which ones fail.
6. **Part 5 (semantics)**
   - Charllson gives you the attribute grammar and the annotated trees.
   - You explain:
     - the agreement rules
     - what the compiler rejects and why
     - how a sentence becomes English
7. **Presentation (3 min):** semantics and the live demo.

---

### How to run Medu
See [CONTRIBUTING.md](../CONTRIBUTING.md): get the code, create the virtual environment, then:

```
python -m medu                       # type sentences at the medu> prompt
python -m medu translate samples/sentences.mdt
```

Or install it from the [latest release](https://github.com/fanyicharllson/medu/releases/latest).

### Beyond the exam
**Mode 1** (small programs written with Medumba keywords, `medu run hello.med`) is not required by the exam.
We show it at the end of the demo as an extra.
