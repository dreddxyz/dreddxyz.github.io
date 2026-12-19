# Dredd Xyz

[Portfolio and contact details (English)](https://dreddxyz.github.io/) · [Портфолио и контакты (русский)](https://dreddxyz.github.io/ru/)

## Refresh the portfolio

Run `python tools/build_profile.py` with Python 3.10+ from the repository root.
The build reads the explicitly pinned repositories in public profile order, fetches
their descriptions and primary languages from GitHub, and renders both homepages.
Predict Anywhere and WickCheck have featured demo screenshots. Remaining pins appear
in Other Works in profile order, followed by the Fiber Doorlist demo hosted here.
The portfolio repository itself is excluded. The two featured stacks are stored in
`studio/project-stack.json`. A visitor can
browse the checked-in pages without JavaScript, an API token or a GitHub request.

If the profile is unavailable or only the portfolio itself is pinned, the build
falls back to the ordered URLs in [`studio/pins.json`](studio/pins.json).
Run `python tools/build_profile.py --config` to use that list explicitly.
Both modes fetch project metadata from GitHub. If the selected list has no usable
projects or metadata is unavailable, the build stops before rewriting either page.
Review and commit both generated HTML files to publish a refresh on GitHub Pages.

Run `python -m unittest tools.test_build_profile` to check pin selection and demo
links in both languages offline.
