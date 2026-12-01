# Grounding protocol (answer to "does it use the books or only mention them?")
Old behaviour: named books. New: (a) look up ledger, (b) if missing grep the book text, (c) write a ledger entry with locator, (d) apply it in the design with a stated implication. A principle not in the ledger and not read in text must be labelled [U] and not attributed to a book.
Tool recipe: `grep -n -i "keyword" /home/claude/books/macdonald.txt | head`, then read +-30 lines. Scanned PDF: run OCR once (pytesseract/ocrmypdf), save .txt, reuse.
