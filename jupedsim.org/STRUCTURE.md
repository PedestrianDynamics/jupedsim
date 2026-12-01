# Structure of jupedsim.org

This is a proposal for organising the content of jupedsim.org before it goes
live with JuPedSim 2.0. It moves no pages yet. Once it is agreed, follow-up
pull requests carry out the moves listed under [Migration](#migration).

## Readers

The website serves three kinds of readers, and each one comes with a
different question:

| Reader | Question | Section |
|--------|----------|---------|
| User | "How do I run a simulation, adapt it to my scenario and understand the result?" | **User guide** |
| Scientist | "What can we learn about pedestrian dynamics with JuPedSim?" | **Studies** |
| Developer | "How does JuPedSim work inside, and how do I change it?" | **Developer guide** |

**News** covers the question shared by all three readers: "What has changed?"

The main navigation is **User guide · Studies · Developer guide · News**, in
that order.

## Where a page lives

The website is built from two Sphinx projects:

- `docs/` is versioned. It is published per release under `/docs/<version>/`,
  and its notebooks are executed at build time.
- `www/` is not versioned. It is published once at the root, and its
  notebooks are never executed.

So the first question for a new page is: **does this page have to change
when JuPedSim changes?** If it does, it goes in `docs/`, next to the code
it describes. If it does not, it goes in `www/`.

| Section | Project | URL |
|---------|---------|-----|
| User guide | `docs/` | `/docs/stable/` |
| Developer guide, internals | `docs/` | `/docs/stable/developer/` |
| Developer guide, contributing | `www/` | `/contributing/` |
| Studies | `www/` | `/studies/` |
| News | `www/` | `/news/` |

## Sections

### User guide (`docs/`)

This section helps someone build, run or interpret a simulation.

1. **Run your first simulation.** One page that takes the reader from
   installation to one visible result. It is the first link of the section.
2. **Examples**, grouped by what the reader wants to do, for example "add a
   second exit", "connect two floors with a staircase" or "measure the flow
   through a door". They build on the one-topic examples of #1771.
3. **Concepts**: geometry, routes and targets, routing with floor fields,
   output.
4. **Pedestrian models**: what each model does, its parameters, and when to
   change them. Pages link to the study a default comes from.
5. **API reference.**

### Studies (`www/`)

A study investigates a pedestrian-dynamics question with JuPedSim and reports
what was found. It is written once and is not updated when JuPedSim changes.
For that reason, every study states the JuPedSim version it was run with.

A study has:

- a question and the reason it matters;
- the simulation setup, with the models and parameters;
- a comparison, for example between models or between variants of the
  geometry;
- the results;
- the limitations: where the interpretation stops;
- two closing links: **Reproduce this study** (scripts, data, JuPedSim
  version) and **Build this in JuPedSim** (the matching example in the
  User guide).

Studies are listed newest first. They keep the front matter of today's
articles (`date`, `author`, `description`).

### Developer guide

This section is for someone who wants to understand or change JuPedSim. It
has two parts, because some of its pages describe the code and others
describe how the project works:

- **Internals (`docs/`)**: architecture, the simulation loop, the routing
  engines and floor fields as implemented, operational models as implemented,
  debugging and profiling. These pages change with the code, so they are
  versioned with it.
- **Contributing (`www/`)**: building and testing, coding style, writing
  for the website. These pages describe how the project works, not one
  release. They are reference pages: they have no `date`, they are not
  sorted by date, and they do not appear in News.

### News (`www/`)

News pages are dated and short: release announcements, project updates, and
notices that point readers to a new study or feature. They appear on the
landing page and in the feed. This section replaces today's **Notes**.

## Placing a borderline page

Place a page by the question it answers, not by its length or its topic. One
topic can produce pages in several sections:

| Question | Section |
|----------|---------|
| Why were the defaults of a model chosen? | Studies |
| What does a parameter control, and when should I change it? | User guide |
| Why does a narrow passage disappear on a coarse grid? | User guide |
| How are floor-field directions interpolated? | Developer guide, internals |

## Current pages

| Page | Proposed home | Reason |
|------|---------------|--------|
| `www/articles/collision-free-speed-model-defaults.md` | Studies | It is a calibration study with results and limitations. The model page in the User guide links to it. |
| `www/articles/floor-fields.md` | User guide, Concepts | It explains a 2.0 feature. That content goes out of date on an unversioned site. |
| `www/articles/coding-style.md` | Developer guide, Contributing | A reference page, not a dated piece. |
| `www/articles/writing-guide.md` | Developer guide, Contributing | Same reason. It also shows the markup the website supports. |
| `www/notes/*` | News | Rename only. |
| `docs/debugging/` | Developer guide, internals | Developer content inside the User guide. |
| `docs/notebooks/` | User guide, Examples | Grouped by task instead of an unordered list. |
| `docs/concepts/`, `docs/pedestrian_models/` | User guide | Unchanged. |
| `docs/history.rst`, `docs/disclaimer.rst`, `docs/citation/` | User guide, at the end | Unchanged. |

Studies published on pedestriandynamics.org that use JuPedSim, such as
[A column at the top of a stair](https://pedestriandynamics.org/notes/copenhagen-stair/),
move into Studies. Each one gets the JuPedSim version it was run with and the
two closing links.

## Migration

Each step is one pull request:

1. Create the Studies, Contributing and News sections in `www/`, move the
   four articles and the notes, and update the navigation, the landing page,
   the theme tests and the path in `CLAUDE.md`.
2. Add the Developer guide to `docs/` and move `docs/debugging/` into it.
3. Move the floor-field article into the User guide, Concepts.
4. Restructure the User guide: "Run your first simulation" and examples
   grouped by task.
5. Move the studies from pedestriandynamics.org.
6. Update the writing guide so that its opening tells contributors which
   section a page belongs in, with the rule from
   [Where a page lives](#where-a-page-lives).
