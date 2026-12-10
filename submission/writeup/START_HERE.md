# The writeup on Lovable: start here

1. Download [`lovable_upload.zip`](lovable_upload.zip) (on GitHub: open it, then "Download raw file") and unzip it.
   It holds the brief, `lovable_prompt.md`, and the six figures, numbered in the order they appear on the page.
2. On lovable.dev, start a new project. Paste the whole of `lovable_prompt.md` into the chat and attach the six
   PNGs. If it takes fewer at once, send the rest in a second message: the brief says where each one goes.
3. Check the page against the brief: every number, the limitations, the six figures in place with their captions.
   Ask in the chat for any fix.
4. Publish, open the public link in a private window (it must open without signing in), and send the link to the
   Spark session: it goes in the manifest's `writeup` field, with `lovable` in `partner_tracks`.

Where each figure goes:

  - 01_method.png: section "What we did and why", after the paragraph that lists the five decisions
  - 02_data_generator.png: section "Method", after the paragraph on the 20,000 records and the splits
  - 03_harm_map.png: section "Results", after the paragraph on the ground-truth decision's over-refusal
  - 04_ablation.png: section "Results", after "Why the expected loss."
  - 05_training_curves.png: section "Results", after "Along training"
  - 06_stated_risk_vs_decision.png: section "What we learned", after its first paragraph

Also here: `README.md` and `index.html`, the same text as a static Hugging Face Space, the fallback.
