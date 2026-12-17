---
date: "2026-09-28"
author: "JuPedSim team"
description: "jupedsim.org now has articles and notes; the documentation moves to /docs/ and the 1.x docs are archived."
---

<!-- SPDX-License-Identifier: LGPL-3.0-or-later -->

# A New jupedsim.org

jupedsim.org used to be the versioned documentation and nothing else. The site
now has a home for content that does not change with every release:
[articles](index.md) like this one and notes, with an
<a href="/notes/feed.xml">RSS feed</a>.

## What Moved Where

- **Landing page, articles and notes** are at the root: `/`, `/articles/`,
  `/notes/`. They are built from the `master` branch.
- **Documentation** of the 2.x releases is published under
  `/docs/<version>/`; <a href="/docs/stable/">/docs/stable/</a> always points to the
  latest release. Until 2.0.0 is released, `/docs/stable/` forwards to the
  archived 1.x documentation.
- **The 1.x documentation** is frozen and archived at
  <a href="/docs/v1x/">/docs/v1x/</a>, with the last release of each minor
  version from 1.0 to 1.4. Old links to pages
  such as `/stable/...` or `/v1.4.2/...` keep working and redirect there.

## Intersphinx Users

If your project links to the 1.x API with `sphinx.ext.intersphinx`, point the
mapping to the archive:

```python
intersphinx_mapping = {
    "jupedsim": ("https://www.jupedsim.org/docs/v1x/v1.4.3/", None),
}
```

Once 2.0.0 is released, projects using the 2.x API map `jupedsim` to
`https://www.jupedsim.org/docs/stable/` instead.
