# Dredd Xyz

[Portfolio and contact details (English)](https://dreddxyz.github.io/) · [Портфолио и контакты (русский)](https://dreddxyz.github.io/ru/)

## Refresh the portfolio

Run `python tools/build_profile.py` with Python 3.10+ from the repository root.
The build reads the explicitly pinned repositories in public profile order, fetches
their descriptions and primary languages from GitHub, and renders both homepages.
The first two pins get covers. Further pins appear in Other Works. A visitor can
browse the checked-in pages without JavaScript, an API token or a GitHub request.

If GitHub's profile markup changes, edit the ordered repository URLs in
[`studio/pins.json`](studio/pins.json). Run `python tools/build_profile.py --config`
to use that order explicitly. Both modes need access to GitHub during regeneration.
If metadata is unavailable, the build exits before rewriting the live pages.
Review and commit both generated HTML files to publish a refresh on GitHub Pages.
