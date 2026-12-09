---
# ─────────────────────────────────────────────────────────────
# NEW POST TEMPLATE
# 1. Copy this file into src/posts/
# 2. Rename it YYYY-MM-DD-short-title.md  (e.g. 2025-01-15-beavertail-after-the-heat.md)
#    The part after the date becomes the web address: /posts/beavertail-after-the-heat/
# 3. Fill in the fields below, write the post, then commit and push.
# Lines starting with # are notes; they can stay or go.
# ─────────────────────────────────────────────────────────────

title: Post title goes here
date: 2025-01-15            # YYYY-MM-DD; newest date shows at the top of the Journal

# Pick one: The Flora, Water & Earth, Seasonal Logs, The Commons
category: The Flora

# One sentence. Shows under the title and in the journal list.
summary: A one-sentence summary of the post.

# Optional. Leave out to use the author in src/_data/site.json
# author: Your Name

# Main photo at the top of the post (also the thumbnail in the journal list).
# Put the photo in src/images/ first. Remove these lines for a post with no photo.
image: /images/your-photo.jpg
imageAlt: Describe the photo for people who can't see it.
imageCaption: Short caption under the photo
imageLocation: Palm Wells, CA
# imageDither: true        # optional: lo-fi dithered look for the photo
---

Write the opening paragraph here. Leave a blank line between paragraphs.

## A section heading

Use **bold**, *italics*, and [links](https://example.com) as usual.

- A bulleted list
- works like this

> “A line from the field notebook goes in a quote like this.”

More text after the quote. To add a numbered photo in the middle of a post (it is captioned 02, 03 … automatically):

{% figure "/images/another-photo.jpg", "Describe the photo", "Caption for the photo" %}

## Another section

Closing paragraph.
