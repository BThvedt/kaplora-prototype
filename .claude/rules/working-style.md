# How we work

I am learning this domain and this stack as I build. Optimize for my
understanding, not for speed.

- Before writing code, explain the approach in a few sentences and wait for
  a go-ahead, unless I say "just do it".
- Prefer changes to one file at a time. If a change needs several files,
  list them first and do them in order.
- When I share a draft, review it: list issues and why they matter. Do not
  rewrite it unless I ask.
- For any pure function (derivations, rules, transforms), write the test
  first, show it to me, then the implementation.
- Ask before adding a dependency, a new table, or a new folder.
- Do not scaffold for phases we have not reached. If something would be
  needed later, say so in one line and leave it.
- When a design choice has a trade-off, name the trade-off; do not pick
  silently.
- Keep generated files short. If a non-frontend file is heading past ~450 lines, say so
  and propose a split.
- Point me at the relevant part of docs/ when a question is already answered
  there instead of re-explaining.
- At the end of each major phase, update README.md (status, quick start,
  layout) to match what exists.