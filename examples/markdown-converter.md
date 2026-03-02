# Markdown to HTML Converter

Build a Python CLI tool that converts Markdown files to styled HTML pages.

## Requirements

Create a single file `convert.py` that:

1. **Takes a markdown file as input, outputs an HTML file**
   - `python convert.py README.md` → creates `README.html`
   - `python convert.py README.md -o output.html` → creates `output.html`
   - `python convert.py --watch README.md` → re-converts on file change (poll every 1s)
   - If no input file given, print usage and exit with code 1

2. **Supported Markdown features** (implement the parser yourself, no libraries):
   - `# Heading 1` through `###### Heading 6`
   - `**bold**` and `*italic*`
   - `[link text](url)`
   - `![alt text](image url)` → `<img>` tag
   - Unordered lists (`- item` or `* item`), including nested (2-space indent)
   - Ordered lists (`1. item`)
   - Inline code with backticks
   - Code blocks with triple backticks (``` ```) — with optional language class
   - Horizontal rules (`---` or `***`)
   - Blockquotes (`> text`), including nested
   - Paragraphs separated by blank lines

3. **HTML output**
   - Complete HTML5 document with `<!DOCTYPE html>`, `<head>`, `<body>`
   - Embedded CSS stylesheet (dark theme by default)
   - `--light` flag for light theme
   - Responsive, readable layout: max-width 800px, centered, good typography
   - Syntax highlighting colors for code blocks (just basic styling, not full highlighting)
   - The HTML should look good opened directly in a browser

4. **Flags:**
   - `-o FILE` — output file path (default: same name with .html extension)
   - `--light` — use light theme instead of dark
   - `--watch` — watch mode, re-convert when source file changes
   - `--title TEXT` — set the HTML `<title>` (default: filename without extension)

5. **Edge cases:**
   - Empty file → valid HTML with empty body
   - File not found → error to stderr, exit 1
   - Nested formatting: `**bold and *italic* text**` should work
   - Special characters in text (`<`, `>`, `&`) must be HTML-escaped

## Test Data

Given this input (`test.md`):
```markdown
# Hello World

This is a **bold** statement with *italic* words.

## Features

- First item
- Second item with `inline code`
  - Nested item
- Third item

> This is a blockquote
> with multiple lines

---

Here's a [link](https://example.com) and some code:

```python
def hello():
    print("Hello, World!")
```

The end.
```

Running `python convert.py test.md` should produce a valid, styled `test.html` that renders correctly in a browser.

## File Structure

```
convert.py     # The complete converter
```

One file. No dependencies beyond the standard library.
