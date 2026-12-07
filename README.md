# waiting place

A Markdown blog built with [Eleventy](https://www.11ty.dev/) and deployed to Neocities by GitHub Actions.

## Write a post

1. Add a file to `src/posts/`, for example `src/posts/2026-12-10-my-post.md`:

   ```markdown
   ---
   title: My post
   date: 2026-12-10
   ---

   Post text in Markdown.
   ```

2. Preview it locally: `npm start`, then open http://localhost:8080
3. Publish it: `git add . && git commit -m "New post" && git push`

GitHub builds the site and uploads `_site/` to Neocities. Progress shows in the repository's **Actions** tab.

## Where things are

| Path | What it is |
|---|---|
| `src/posts/` | Blog posts (Markdown) |
| `src/about.md` | About page |
| `src/_data/site.json` | Site title, description |
| `src/_includes/layouts/` | Page templates |
| `src/css/style.css` | Styles |
| `src/images/` | Images (create the folder; copied as-is) |
| `.github/workflows/deploy.yml` | Build and deploy to Neocities |
