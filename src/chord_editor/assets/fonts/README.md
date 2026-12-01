# Bundled fonts

These fonts come from the official Google Fonts repository and are
distributed under the SIL Open Font License 1.1. Each family includes its own
`OFL.txt` copyright and license notice.

- [Noto Sans](https://github.com/google/fonts/tree/main/ofl/notosans)
- [Noto Serif](https://github.com/google/fonts/tree/main/ofl/notoserif)
- [Open Sans](https://github.com/google/fonts/tree/main/ofl/opensans)
- [Inter](https://github.com/google/fonts/tree/main/ofl/inter)
- [Lato](https://github.com/google/fonts/tree/main/ofl/lato)
- [Source Sans 3](https://github.com/google/fonts/tree/main/ofl/sourcesans3)

Variable font sources are instantiated as separate static Light, Regular, Bold,
and corresponding italic faces where supplied. This avoids Qt's Windows PDF backend merging
regular and bold instances into a single bold font resource. Lato's upstream
static faces are unmodified. Original copyright and OFL notices are retained.

`sources.json` records source URLs, source and output SHA-256 checksums, and the
pinned axes for derived faces. To rebuild, install FontTools 4.69.1 in the local
development environment and run `python tools/build_static_fonts.py` from the
repository root. Original sources are verified and cached under `tmp/font-sources`.
FontTools is not needed to run or distribute the app. Fonts are registered
privately with Qt; no operating system font installation is needed.
