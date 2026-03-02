# Word Frequency Analyzer

Build a Python CLI tool that analyzes word frequency in text files.

## Requirements

Create a single file `main.py` that:

1. **Reads from stdin OR a file argument**
   - `echo "hello world" | python main.py` — reads from stdin
   - `python main.py input.txt` — reads from file
   - If no input and no file, print usage and exit with code 1

2. **Counts word frequency** (case-insensitive)
   - Strip punctuation (periods, commas, quotes, etc.) from word boundaries
   - "Hello" and "hello" are the same word
   - Hyphenated words stay together: "well-known" is one word

3. **Output format** — print the top 10 words, one per line:
   ```
   the: 42
   and: 28
   to: 19
   ```
   - Sorted by count descending, then alphabetically for ties
   - Left-aligned word, right after colon and space, then count
   - If fewer than 10 unique words, print all of them

4. **Flags:**
   - `--top N` — show top N words instead of 10
   - `--min N` — only show words that appear at least N times
   - `--ignore-words FILE` — path to a file with words to exclude (one per line)
   - `--json` — output as JSON array of `{"word": "the", "count": 42}` objects

5. **Edge cases:**
   - Empty input → print "No words found." and exit 0
   - File not found → print error to stderr and exit 1
   - Numbers are valid words ("42" counts as a word)

## Test Data

When run with no flags on this input:

```
The quick brown fox jumps over the lazy dog.
The dog barked at the fox, and the fox ran away.
Quick brown foxes are quicker than lazy dogs.
```

Expected output:
```
the: 5
fox: 3
brown: 2
dog: 2
lazy: 2
quick: 2
and: 1
are: 1
at: 1
away: 1
```

When run with `--top 3`:
```
the: 5
fox: 3
brown: 2
```

When run with `--json --top 3`:
```json
[{"word": "the", "count": 5}, {"word": "fox", "count": 3}, {"word": "brown", "count": 2}]
```

## File Structure

```
main.py     # The complete CLI tool
```

One file. That's it.
