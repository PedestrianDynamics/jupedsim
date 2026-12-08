---
date: "2026-09-28"
author: "JuPedSim team"
description: "How to write articles and dev notes for jupedsim.org, and a live reference of the markup the website supports."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# Writing for jupedsim.org

jupedsim.org is a Sphinx project in the `jupedsim.org/www/` folder of the
[JuPedSim repository](https://github.com/PedestrianDynamics/jupedsim). Articles
live in `jupedsim.org/www/articles/`, dev notes in `jupedsim.org/www/notes/`. Both are MyST Markdown (or
Jupyter notebooks for articles). This page is itself a dev note and shows every
piece of markup the website supports, so you can compare source and rendering.

## Articles and dev notes

**Articles** are for everyone who uses JuPedSim: longer, curated pieces and
release announcements. Add the file to `jupedsim.org/www/articles/` and
list it in the hidden toctree of `jupedsim.org/www/articles/index.md`; the order there is the
previous/next order. The list on `/articles/` itself is sorted by date, newest
first.

**Dev notes** are dated pieces for developers of JuPedSim. Name the file
`jupedsim.org/www/notes/YYYY-MM-DD-slug.md`; the dev notes index picks it up automatically,
newest first, and the note appears in the RSS feed at `/notes/feed.xml` and on
the landing page.

## Cookbook recipes

The cookbook in the documentation (`jupedsim.org/docs/cookbook/`) answers
questions of the form *How do I ...?*. Each recipe solves one task with a
complete script. Keep the runnable recipe beside its documentation: the script
for the page `cookbook/routing.rst` lives in `cookbook/routing/`. Include code
from that file, offer the complete script for download, and have CI run it.
When the recipe promises a specific outcome, check that outcome.

- Show the whole script when the task is the whole script, for example a
  minimal simulation. Otherwise mark the part that matters with
  `# [recipe-start]` and `# [recipe-end]` and include only that part with
  `literalinclude` and `:start-after:` / `:end-before:`. Markers keep the
  excerpt in place when the script changes; line numbers do not.
- Give the complete script with `:download:` and state the result the reader
  should see.
- `python_modules/jupedsim/tests/test_examples.py` runs every script under
  `cookbook/`. When the page promises a result, print it in a fixed order and
  add the end of the printed line to `EXPECTED_OUTPUT` in that test. Leave out times and other values
  that can differ in the last digit between platforms.

## Pages that explain simulation behaviour

The user guide section *Common problems* in the
documentation (`jupedsim.org/docs/understanding/`) collects pages that start
from behaviour users see in their own runs. A user brings their own simulation
and wants to interpret it. A study, in contrast, follows an investigation we
did, such as removing a column at a stair. Both need the same care
with evidence; what the reader came to do decides where a page belongs.

For each behaviour you explain, start with what the user sees, show a small
example, explain the mechanism, and give the reader a check they can run. Each
page covers several behaviours and keeps its symptom table and shared setup;
each example follows these steps:

1. **Start with what the user sees**, in the words they would use, for example
   "a single agent stops in front of the door".
2. **Show the smallest run that produces it**, with a figure or a short clip.
3. **Explain the mechanism**, with values: which force, which parameter, which
   grid cell.
4. **Give one check** the reader can run on their own simulation, and say what
   each result of that check tells them.

Keep figures, clips and parameter sweeps where they help with the check.
A remedy without the mechanism ("try a smaller `dt`") can hide the cause and
leave the reader with a simulation they still misunderstand. Add each new
symptom as a row to the table *What did you observe?* on the landing page
`understanding/index.rst`, and put the script that reproduces the figures and
numbers next to the page.

## Front matter

Every Markdown article and note starts with YAML front matter. All three keys are
required and are plain strings:

```yaml
---
date: "2026-09-28"          # ISO date, used for sorting and the feed
author: "Jane Doe"
description: "One sentence shown in listings and the feed."
---
```

The first heading of the document is its title. Keep exactly one top-level
heading per page. A missing or invalid `date` fails the build.


## Notebook articles

An article can also be a Jupyter notebook (`.ipynb`). Its front matter goes
into the notebook metadata instead of a Markdown cell, as top-level keys:

```json
{
  "metadata": {
    "date": "2026-09-28",
    "author": "Jane Doe",
    "description": "One sentence shown in listings and the feed.",
    "kernelspec": {"name": "python3", "display_name": "Python 3"}
  }
}
```

The first Markdown cell starts with the `# Title`. Notebook articles are never
executed by the build: an article is not tied to a `jupedsim` version, so it
is rendered with the outputs it was committed with. Run the notebook against
the `jupedsim` version it is about and commit it with its outputs; a notebook
without outputs shows its code only. Interactive outputs such as plotly
figures are not supported and fail the build; save them as static images
instead.
## Headings

Use `##` for sections and `###` for subsections; they appear in the
"On this page" table of contents.

### A subsection

Deeper levels work too, but rarely help the reader.

## Text

Paragraphs are separated by a blank line. Use *emphasis*, **strong**,
`inline code` and [links](https://www.jupedsim.org/). Link to other pages of the
website with relative paths, e.g. [the dev notes](index.md), and to the
documentation (which is a separate project) with an HTML link and an
absolute path, `<a href="/docs/stable/">/docs/stable/</a>`, which renders as
<a href="/docs/stable/">/docs/stable/</a>.

- Bullet lists
- use `-`

1. Numbered lists
2. use `1.`

## Admonitions

````md
```{note}
Something the reader should know.
```
````

```{note}
Something the reader should know.
```

```{tip}
A helpful shortcut.
```

```{warning}
Something that can go wrong.
```

:::{important}
With the `colon_fence` extension, `:::` works as a fence as well.
:::

## Code

Fenced code blocks carry a language label that selects the highlighting:

```python
import jupedsim as jps
import shapely

geo_builder = jps.GeometryBuilder()
geo_builder.add_region(
    polygon=shapely.Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]),
    height=0.0,
)
simulation = jps.Simulation(
    model=jps.CollisionFreeSpeedModel(), geometry=geo_builder.build()
)
```

```bash
pip install jupedsim
```

```{code-block} python
:caption: A code block with a caption
:emphasize-lines: 2

for _ in range(100):
    simulation.iterate()
```

## Tables

| Model | Kind | Since |
|-------|------|-------|
| Collision-free speed | velocity based | 1.0 |
| Social force | force based | 1.1 |
| Anticipation velocity | velocity based | 1.3 |

## Math

Inline math uses dollars, e.g. $v_i = \frac{\Delta x_i}{\Delta t}$. Display
math uses double dollars:

$$
\vec{F}_i = m_i \frac{\vec{v}_i^0 - \vec{v}_i}{\tau} + \sum_{j \neq i} \vec{F}_{ij}
$$

Give an equation a label to number it and refer to it with
`` {eq}`label` ``:

````md
```{math}
:label: velocity-update

\vec{v}_i(t + \Delta t) = \vec{v}_i(t) + \frac{\vec{F}_i}{m_i} \Delta t
```
````

```{math}
:label: velocity-update

\vec{v}_i(t + \Delta t) = \vec{v}_i(t) + \frac{\vec{F}_i}{m_i} \Delta t
```

Equation {eq}`velocity-update` is the explicit Euler step. Multi-line
equations use amsmath environments directly in the Markdown:

\begin{align*}
x_i(t + \Delta t) &= x_i(t) + v_i \Delta t \\
y_i(t + \Delta t) &= y_i(t) + w_i \Delta t
\end{align*}

Math is rendered to MathML at build time; no external script is loaded. The
renderer covers common LaTeX math; `\label` and `\tag` inside the formula
are not supported (use the `:label:` option), and anything it cannot render
is reported as a build warning with the file and line.

## Figures

```{figure} ../_static/jupedsim.svg
:alt: The JuPedSim logo
:width: 160px

A figure with a caption. Put images next to the article or in `jupedsim.org/www/_static/`.
```

Draw plots with the site's plot style: a script that makes figures loads
`jupedsim.org/theme/jupedsim.mplstyle` with `plt.style.use(...)` and picks
colours from the slots `"C0"` to `"C5"`. Notebooks in the documentation get
the style without loading it.

## Footnotes

Footnotes use labels[^label] and are collected at the end of the page[^2].

[^label]: This is the first footnote.
[^2]: And this is the second one.
