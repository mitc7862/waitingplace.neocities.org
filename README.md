# waiting place

A Markdown blog built with [Eleventy](https://www.11ty.dev/) and deployed to Neocities by GitHub Actions.

## Write a post

1. Copy `post-template.md` into `src/posts/` and rename it `YYYY-MM-DD-short-title.md`.
2. Put the post's photos in `src/images/`.
3. Fill in the fields at the top (title, date, category, summary, image) and write the post. The template explains each field.
4. Preview it locally: `npm start`, then open http://localhost:8080
5. Publish it: commit and push. GitHub builds the site and uploads it to Neocities.

The newest post is featured at the top of the Journal page; older posts are listed under "From the journal".

In a post:
- `> quote` becomes a "From the field notebook" callout.
- `{% figure "/images/photo.jpg", "Alt text", "Caption" %}` adds a numbered photo (02, 03 …).

## Where things are

| Path | What it is |
|---|---|
| `src/posts/` | Blog posts (Markdown) |
| `post-template.md` | Starting point for new posts (not published) |
| `src/about.md` | About page |
| `src/plants.md` | Plant Index page (placeholder) |
| `src/_data/plants.json` | Plant data for the Plant Index (generated; see `data/README.md`) |
| `data/` | Plant data sources and scripts; rebuild with `sh data/build.sh` (not published to Neocities) |
| `src/_data/site.json` | Site title, tagline, author, place facts in the header, menu (add new pages above About, which stays last), contact link |
| `src/_includes/layouts/` | Page templates |
| `src/_includes/partials/` | Pieces shared by the templates (top photo, guestbook, dither filter) |
| `src/css/style.css` | Page layout, in numbered sections (contents list at the top); uses the parts in `components.css` |
| `src/css/components.css` | Colors, type and parts (facts, tables, marks, symbols, charts); see them with their code at `/components/` while `npm start` is running |
| `src/components.njk` | The `/components/` showcase page. Only made by `npm start`; left out of `npm run build`, so it is never published |
| `src/js/plant-diagram.js` | The Plant Index diagram; its settings (ring spacing, height scale) are at the top |
| `src/images/` | Photos (copied as-is) |
| `.github/workflows/deploy.yml` | Build and deploy to Neocities |
