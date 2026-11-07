# Browser contract check

Run `./scripts/test-browser.sh` from a host with Docker, Node.js, npm, curl, and the existing `arxiv-app:local` image. The script installs pinned Playwright 1.65.0 and its headless Chromium into `/tmp/arxiv-browser`; it does not rebuild application images or receive `.env` credentials. A temporary container serves the real Gradio code on loopback port 7862 and a controlled backend internally. The container is removed on exit. Set `BROWSER_PORT` if that host port is occupied.

The browser verifies blank input, provisional streaming, final citation/excerpt/source display, replacement of a previous answer by a terminal error, and malformed-stream handling. It uses the real browser, Gradio event queue, Python callback, and HTTP/SSE transport; only the research API is replaced. This is repeatable UI contract coverage, not a live Gemini or ingestion test. Browser-specific checks are manual and are not yet part of GitHub CI.

The host needs Chromium's OS libraries. On a normal Ubuntu test host, Playwright's `install-deps chromium` command prepares them. In the recorded Codespace run, missing libraries were downloaded and extracted under `/tmp/arxiv-browser/libs` instead of installed globally. To reuse that existing local setup:

```bash
LD_LIBRARY_PATH=/tmp/arxiv-browser/libs/usr/lib/x86_64-linux-gnu \
  ./scripts/test-browser.sh
```

That temporary library directory is not included in Git and may disappear after a Codespace reset. On a fresh machine, install the supported browser prerequisites for that OS. Result JSON defaults to `/tmp/arxiv-browser/result.json`; use `BROWSER_REPORT` to choose an artifact path. No screenshot containing local account or research data is taken by default.

For a read-only check that a newly ingested paper is visible in the real Gradio UI, set `BROWSER_LIVE_TITLE` to its exact title and run `node tests/browser/live_corpus.cjs` with the same `NODE_PATH`, `PLAYWRIGHT_BROWSERS_PATH`, and any required `LD_LIBRARY_PATH`. It opens port 7861 by default, refreshes the corpus list, and checks the title. It submits no question and makes no Gemini request. The application must have already indexed that paper; this check never seeds live data itself.
