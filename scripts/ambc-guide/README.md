# AmBC detection guide — editing instructions

The live guide is a separate optional resource at `/research-explainers/ambc-detection-guide/`.

## Edit the content

Open `scripts/ambc-guide/content.md` in GitHub and select **Edit**. Commit to `main` when the technical review is complete. The existing Pages workflow builds the guide on the next deployment; the main academic homepage, CV, report archive, and other publication records are independent.

The source uses a small Markdown/LaTeX format:

```
## unique-section-slug | Section title
One or more short paragraphs with inline math \(v_i\).
$$
v_i=|h_i|^2P_s+\sigma^2.
$$
- \(v_i\): Explain the symbol and its units.
- \(P_s\): Explain the source power.
### Proof
Explain intermediate steps and assumptions. A proof may contain more displayed equations.
### Interpretation
Add an optional physical explanation or limiting case.
```

- The first `#` heading controls the public page title and its catalogue links. Add a unique `\label{eq:example}` on its own line at the end of a display equation; reference it from prose with `\eqref{eq:example}`. Numbering and links are generated automatically, and missing or duplicate labels are rejected by the build.
- Preserve each section slug when editing; notes use stable section IDs and exact quoted text. Inserting or replacing a passage may invalidate an existing browser-local highlight.
- Each section has one main display equation and one or more explanation bullets. Additional `### Proof` blocks are collapsible; other `###` blocks are explanatory callouts. Equation numbers and navigation are generated automatically.
- Prose and inline/display math are rendered, not displayed as raw LaTeX. The Copy LaTeX buttons retain exact equation source. Existing formulas have pre-rendered native MathML in `math-cache.json`; a changed or newly added formula is typeset by a pinned KaTeX browser renderer on demand. If that renderer is unavailable, new formulas show a rendering status rather than raw LaTeX. The cache need not be edited by hand.
- Verify every change against the model assumptions, dimensions, and published evidence. Do not add confidential or unpublished results to this public repository. The guide is a conditional educational derivation, not a new publication or a DOI deposit.

`template.html` holds presentation and local note-taking behavior. `math-cache.json` is generated reference data; do not edit its MathML manually. `scripts/build_ambc_guide.py` is the small build adapter. Ordinary text and equation changes belong only in `content.md`.
