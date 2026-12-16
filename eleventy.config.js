export default function (eleventyConfig) {
  // Copy these folders to the built site as-is
  eleventyConfig.addPassthroughCopy("src/css");
  eleventyConfig.addPassthroughCopy("src/images");
  eleventyConfig.addPassthroughCopy("src/js");
  // D3's physics, for the Plant Index diagram
  for (const name of ["d3-dispatch", "d3-quadtree", "d3-timer", "d3-force"]) {
    eleventyConfig.addPassthroughCopy({ [`node_modules/${name}/dist/${name}.min.js`]: `js/${name}.min.js` });
  }

  // The /components/ showcase is only for local preview (npm start), not published
  if (process.env.ELEVENTY_RUN_MODE === "build") eleventyConfig.ignores.add("src/components.njk");

  // Smart punctuation in Markdown: "quotes" → “curly quotes”, it's → it’s,
  // -- → en dash, --- → em dash, ... → ellipsis
  eleventyConfig.amendLibrary("md", (md) => md.set({ typographer: true }));

  // All Markdown files in src/posts, newest first
  eleventyConfig.addCollection("posts", (api) =>
    api.getFilteredByGlob("src/posts/*.md").sort((a, b) => b.date - a.date)
  );

  // "OCT 24, 2024"
  eleventyConfig.addFilter("shortDate", (date) =>
    new Date(date).toLocaleDateString("en-US", {
      year: "numeric", month: "short", day: "2-digit", timeZone: "UTC",
    })
  );
  // "2024-10-24" (for <time datetime="">)
  eleventyConfig.addFilter("isoDate", (date) =>
    new Date(date).toISOString().slice(0, 10)
  );
  // Minutes to read, at about 200 words a minute
  eleventyConfig.addFilter("readingTime", (html) => {
    const words = String(html || "").replace(/<[^>]+>/g, " ").trim().split(/\s+/).length;
    return Math.max(1, Math.round(words / 200));
  });

  // {% figure "/images/photo.jpg", "Alt text", "Caption" %} inside a post.
  // Figures are numbered automatically (the photo at the top of the post is 01).
  eleventyConfig.addShortcode("figure", (src, alt = "", caption = "") =>
    `<figure class="figure-numbered"><img src="${src}" alt="${alt}" loading="lazy">` +
    (caption ? `<figcaption>${caption}</figcaption>` : "") +
    `</figure>`
  );

  // Calscape height in inches, {min, max} → "3–12 ft" or "4–19 in"
  eleventyConfig.addFilter("heightRange", (h) => {
    if (!h || !h.max) return "";
    const ft = h.max >= 24;
    const fmt = (n) => (ft ? Math.round((n / 12) * 10) / 10 : n);
    const min = h.min && h.min !== h.max ? `${fmt(h.min)}–` : "";
    return `${min}${fmt(h.max)} ${ft ? "ft" : "in"}`;
  });

  // How many plants are of a type ("tree / shrub" counts as both)
  eleventyConfig.addFilter("ofType", (plants, type) =>
    plants.filter((p) => p.plant_category.split(" / ").includes(type)).length
  );

  // Changes on every build, so browsers fetch the new stylesheet after a deploy
  // instead of reusing an old cached copy (see the CSS link in base.njk).
  eleventyConfig.addGlobalData("buildTime", () => Date.now());

  return {
    dir: { input: "src", output: "_site" },
  };
}
