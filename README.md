# React and JavaScript interview questions

A study site with 268 interview questions and their answers: 75 on React and 193 on JavaScript. Built for phones first, and works side by side on larger screens.

- Search across every question and answer
- Filter by level, by what you have not learned yet, or by what you saved
- "Quiz me" hides each answer until you ask for it
- Progress is kept in your browser
- Light and dark themes, and works offline once visited (over HTTPS)

## Run it

There is no build step and there are no dependencies. Open `index.html`, or serve the folder:

```sh
python3 -m http.server 8000
```

To host it on GitHub Pages: **Settings → Pages → Deploy from a branch → `main` / root**.

## Files

| Path | What it is |
| --- | --- |
| `data/questions.js` | Questions and answers, generated from the PDFs |
| `data/notes.js` | Hand-written updates where the guides are outdated or wrong. Add yours here |
| `tools/extract.py` | Rebuilds `questions.js` from the PDFs (needs `pymupdf`) |
| `index.html`, `styles.css`, `app.js` | The site |
| `sw.js` | Offline support |

## Credit

The questions and answers come from the NamasteDev interview guides, © 2025 [NamasteDev](https://namastedev.com). Anything labelled "Update" was added in this repo.
