# Dredd Xyz

[Portfolio and contact details (English)](https://dreddxyz.github.io/) · [Портфолио и контакты (русский)](https://dreddxyz.github.io/ru/)

## Share a project

These links scroll to the project and highlight it, even with JavaScript disabled.

| Project | English | Русский |
| --- | --- | --- |
| Predict Anywhere | [EN](https://dreddxyz.github.io/#predict-anywhere) | [RU](https://dreddxyz.github.io/ru/#predict-anywhere) |
| WickCheck | [EN](https://dreddxyz.github.io/#wickcheck) | [RU](https://dreddxyz.github.io/ru/#wickcheck) |
| Secure Vault | [EN](https://dreddxyz.github.io/#secure-vault) | [RU](https://dreddxyz.github.io/ru/#secure-vault) |
| Fiber Doorlist | [EN](https://dreddxyz.github.io/#fiber-doorlist) | [RU](https://dreddxyz.github.io/ru/#fiber-doorlist) |

## Refresh the portfolio

Run `python tools/build_profile.py` with Python 3.10+ from the repository root.
The build reads pinned repositories in public profile order. Only projects
listed in [`studio/projects.json`](studio/projects.json) appear on the website.
Predict Anywhere and WickCheck have featured demo screenshots. The remaining
approved pins appear in Other Works, followed by Fiber Doorlist. Edit this file
to change product names, technology
labels, localized case descriptions and clip captions. Repository slugs still
determine source URLs. Put matching silent MP4 files and WebP posters in
`previews/demos/`. Clips load on demand and open directly without JavaScript.
The two featured stacks are stored in `studio/project-stack.json`. A visitor can
browse the checked-in pages without JavaScript, an API token or a GitHub request.

If the profile is unavailable or none of its pins are in the public project list,
the build falls back to the ordered URLs in [`studio/pins.json`](studio/pins.json).
Both paths ignore unlisted repositories before fetching metadata and treat
different capitalizations of the same GitHub repository as one project.
Run `python tools/build_profile.py --config` to use that list explicitly.
If the fallback list has no approved projects or metadata is unavailable,
the build stops before rewriting either page.
Review and commit both generated HTML files to publish a refresh on GitHub Pages.

Run `python -m unittest tools.test_build_profile` to check pins, demos, contact
links and link previews in both languages offline.

## Link preview

Both languages share [one preview image](studio/share-card.png). Each homepage
provides its own title, description, image description and canonical URL.
To refresh the image, open [the source layout](tools/share-card.html) in Chrome
at 100% zoom and a device pixel ratio of 1. In DevTools, right-click the
`<main>` element and choose **Capture node screenshot**. Save the 1200 × 630
PNG as `studio/share-card.png`. The layout uses the site's local font and artwork.
