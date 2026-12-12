---
date: "2026-09-28"
author: "JuPedSim team"
description: "jupedsim.org now has articles, dev notes and a V+V report; the documentation moves to /docs/ and the 1.x docs are archived."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# A new jupedsim.org

jupedsim.org used to be the versioned documentation and nothing else. The site
now has a home for content that does not change with every release:
[articles](index.md) like this one for users of JuPedSim, and
[dev notes](../notes/index.md) for its developers. The dev notes have an
<a href="/notes/feed.xml">RSS feed</a>.

## What is on the site

- **Articles** explain how JuPedSim is used and why it behaves as it does,
  e.g. [floor fields](floor-fields.md),
  [a multi-storey building](multi-storey-building.md) and
  [the defaults of the collision-free speed model](collision-free-speed-model-defaults.md).
- **Dev notes** record decisions of the developers, such as the
  [coding style](../notes/2026-10-09-coding-style.md), and the
  [writing guide](../notes/2026-09-28-writing-guide.md) for anyone who wants to
  contribute an article.
- **The V+V report** lists the verification and validation tests (RiMEA,
  NIST) and their results for each release, at
  <a href="/vv/stable/">/vv/stable/</a>.
- **Cite JuPedSim**: the landing page has a <a href="/#cite-jupedsim">BibTeX entry</a>,
  and the Zenodo link in the top bar leads to the DOI of every release.

One search box in the top bar covers the articles, the dev notes, the current
documentation and the current V+V report.

## What moved where

- **Landing page, articles and dev notes** are at the root: `/`, `/articles/`,
  `/notes/`. They are built from the `master` branch.
- **The V+V report** of each release is published under `/vv/<version>/`;
  <a href="/vv/stable/">/vv/stable/</a> points to the latest one.
- **Documentation** of the 2.x releases is published under
  `/docs/<version>/`; <a href="/docs/stable/">/docs/stable/</a> always points to the
  latest release. Until 2.0.0 is released, `/docs/stable/` forwards to the
  archived 1.x documentation.
- **The 1.x documentation** (v1.0.0 to v1.4.2) is frozen and archived
  unchanged at <a href="/docs/v1x/v1.4.2/">/docs/v1x/v1.4.2/</a>. Old links to pages
  such as `/stable/...` or `/v1.4.2/...` keep working and redirect there.

## Intersphinx users

If your project links to the 1.x API with `sphinx.ext.intersphinx`, point the
mapping to the archive:

```python
intersphinx_mapping = {
    "jupedsim": ("https://www.jupedsim.org/docs/v1x/v1.4.2/", None),
}
```

Once 2.0.0 is released, projects using the 2.x API map `jupedsim` to
`https://www.jupedsim.org/docs/stable/` instead.
