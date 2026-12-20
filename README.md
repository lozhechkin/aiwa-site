# AIWAlanding (`aiwa.build`)

Official open-source website, interactive DIY Lego configurator, PR/FAQ manifesto, and documentation portal for **[AIWA](https://github.com/lozhechkin/aiw)** (*Artificial Intelligence Workspace Assistant*, named after **quince** — *Cydonia oblonga*).

## Design & stack

- **Zero build bloat:** Pure semantic HTML5, Swiss-botanical flat CSS design system (`#F7F4EC` paper / `#141513` graphite terminal, `#C89B2B` quince ochre, `#2F4F3E` botanical sage), vanilla JS interactive Lego configurator, 6-language JSON catalogs (`i18n/{en,ru,de,zh,es,fr}.json`) + deterministic template rendering (`templates/home.html`), and a pure Python 3.9+ static builder (`build.py`).
- **SHA-256 verified output:** `python3 build.py` compiles `src/` + `i18n/` + `templates/` into `dist/` with a deterministic `build-manifest.json`, ready for Cloudflare Pages or AIWA's `deploy-preview` / `deploy-promote` gate. Use `python3 build.py --sync-src` after editing `i18n/*.json` or `templates/home.html` to refresh committed static pages in `src/`.
- **Strict hygiene:** Offline unit tests (`tests/test_site_build.py`) plus pinned `gitleaks 8.30.1` secret scanning on every PR.

## Build & test locally

```bash
python3 build.py
python3 -m unittest discover -s tests
python3 -m http.server --directory dist 8080
```

Released under the [MIT License](LICENSE).
