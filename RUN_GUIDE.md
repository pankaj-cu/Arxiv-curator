# Run the arXiv Curator after cloning

This guide starts the **Gemini version in this repository** on a new machine. The project files are at the repository root: the directory containing `compose.yml`, `src/`, and `scripts/`. You do not need Ollama or a host Python environment for the application; Docker runs the services.

## 1. Prepare the machine

Install Git, Docker with the Compose plugin (Docker Desktop on macOS/Windows or Docker Engine plus Compose on Linux), Bash, and Python 3 for the small setup script. On Windows, run these commands in a WSL2 terminal with Docker Desktop's WSL integration enabled. Start Docker before continuing.

This is a multi-service stack. Plan for roughly **16 GB of RAM** and substantial free space for Docker images, model downloads, and data. A 32 GB disk can be tight. Check available space before the first build and again afterward. The current setup was exercised in a Linux Codespace; another OS or CPU architecture may need adjustments to Docker images or resource limits.

Check that the tools work:

```bash
git --version
docker --version
docker compose version
docker info
python3 --version
```

If `docker info` cannot connect, start Docker or fix Docker access before proceeding. Make sure ports 7861, 8000, 8080, 3001, 5601, and 8888 are available; `compose.yml` also publishes database and supporting-service ports.

## 2. Clone your repository

```bash
git clone https://github.com/pankaj-cu/Arxiv-curator.git
cd Arxiv-curator
```

All remaining commands in this guide run from this directory. Do **not** change into an `arxiv_curator` or `production-agentic-rag-course` subfolder.

## 3. Create your local `.env`

```bash
cp .env.example .env
python3 scripts/init_env.py
```

The script fills empty local passwords and secrets. It does not overwrite values already set in `.env`. Keep this file: the generated credentials are also used by persistent services. `.env` is Git-ignored; never commit it or paste its contents into chat or issues.

Open `.env` in your editor and set these values:

```dotenv
GEMINI_API_KEY=your_google_ai_studio_key
JINA_API_KEY=your_jina_key
TELEGRAM__ENABLED=false
```

Gemini answers questions; Jina generates embeddings for indexing and hybrid search. Telegram is optional. If you want the bot, set `TELEGRAM__ENABLED=true` and fill `TELEGRAM__BOT_TOKEN` with your BotFather token. `GEMINI_MODEL` in `.env` selects the model available to your Gemini key; the example provides a default. Leave the generated Langfuse, Airflow, and Jupyter secrets as they are.

This file is machine-specific. A fresh clone on another desktop needs its own `.env`. Git does not copy your existing keys, indexed papers, or Docker volumes.

## 4. Build and start the whole stack

```bash
./scripts/start.sh
```

The script builds missing API and CPU-only Airflow/Docling images one after the other, then starts the services together. Later runs reuse those images. Pass `--build` to the script if you change Dockerfiles or dependencies and need new images. The first build downloads several images and dependencies. The first PDF parsing run later downloads Docling models, so allow time and disk space for both steps. A Codespace-specific network repair runs only when its Docker bridge needs it; on a normal desktop it normally does nothing.

Check the result without printing your secrets:

```bash
docker compose ps
curl -f http://localhost:8000/api/v1/live
df -h .
```

On Windows, use the first two commands from WSL; open the URLs below in your browser. If a container is still starting, wait and check `docker compose ps` again. To inspect a failure, use `docker compose logs --tail=100 api` or replace `api` with `airflow`, `opensearch`, or another service name. Do not run plain `docker compose config`: it prints expanded credentials; `docker compose config --quiet` is safe for validation.

## 5. Ingest the first papers

A new machine starts with an **empty search index**. Open Airflow at <http://localhost:8080>. Log in as `admin`; the password is `AIRFLOW_ADMIN_PASSWORD` in your local `.env`. Find the `arxiv_paper_ingestion` DAG, unpause it, and trigger a manual run with this configuration:

```json
{"latest": true, "max_results": 2}
```

Watch the tasks finish: setup, fetch and parse, index, report, cleanup. The first parse can take longer because Docling downloads its models. If the run fetches no papers, inspect the Airflow task logs for an arXiv request or parsing problem. The `latest` option is meant to avoid depending on a specific submission date.

The DAG also has a schedule: **Monday through Friday at 06:00 UTC**. It runs only while the computer and Airflow are on, and it does not backfill every missed day (`catchup=False`). Its normal scheduled run targets a recent day's `cs.AI` papers, with a default limit of five for this adaptation. It is not an on-demand search of all arXiv.

## 6. Use and inspect the running project

| Open locally | What it does | Login |
| --- | --- | --- |
| <http://localhost:7861> | Gradio question-answering UI | None |
| <http://localhost:8000/docs> | FastAPI endpoint docs | None |
| <http://localhost:8080> | Airflow ingestion runs | `admin` / `AIRFLOW_ADMIN_PASSWORD` |
| <http://localhost:3001> | Langfuse request traces | `LANGFUSE_ADMIN_EMAIL` / `LANGFUSE_ADMIN_PASSWORD` |
| <http://localhost:5601> | OpenSearch Dashboards | None in this local setup |
| <http://localhost:8888> | JupyterLab | `JUPYTER_TOKEN` |

In Gradio, open **“What can I ask? Browse indexed papers”**. Ask about a listed paper's contribution, method, or results. A question about a paper that has not been ingested may get an insufficient-evidence answer. For a direct check of the corpus, open <http://localhost:8000/api/v1/hybrid-search/indexed-papers>. Then run `notebooks/fullstack_codespaces.ipynb` in Jupyter one cell at a time to see search, answering, traces, and concurrency. The older week-by-week notebooks still describe the upstream Ollama version and may require adaptation.

If you use a Codespace instead of a desktop, open these ports through its **Ports** panel and keep them private. The URLs above are for a browser on the same machine as Docker.

## 7. Stop, restart, and keep your data

```bash
docker compose down
```

This stops the containers but keeps the named volumes containing databases, indexed papers, and downloaded models. On a normal desktop, start the existing stack again with `docker compose up -d`; use `./scripts/start.sh` if images need building or after a Codespace restart. Check `docker compose ps` afterward.

Do **not** use `docker compose down -v` unless you intend to erase the project's Docker volumes and re-ingest papers. If you change API keys in `.env`, recreate the containers that read them; `docker compose up -d --force-recreate` is a straightforward way to apply all changed settings. Keep the same `.env` when restarting existing volumes.

For deeper Codespace-specific troubleshooting, network repair, ports, and worker experiments, see [CODESPACES.md](CODESPACES.md). To learn what each part does, see [LEARNING_PATH.md](LEARNING_PATH.md).

## Check the upgraded API and evaluate it

After starting the stack, use the existing images for tests:

```bash
./scripts/test-container.sh -q
./scripts/test-container.sh --ingestion -q
```

Open Gradio and ask about an indexed paper. During streaming, citations are provisional; after completion, expand the cited excerpts and check whether they support the answer. In FastAPI docs inspect `citation_status`, `abstained`, `cache_hit`, `fallback`, `usage`, and `trace_id`. A valid label establishes passage identity; claim support still requires review.

If only mounted Python source changed, apply it with `docker compose restart api gradio telegram`; no image rebuild is required. Dependency or Dockerfile changes still need `./scripts/start.sh --build`.

For evaluation commands, quota/cost controls, the local frozen corpus, and performance reproduction, follow [evals/README.md](evals/README.md). Provider evaluation is an explicit paid operation; offline tests use mocked dependencies. Raw corpus/runs stay local and ignored by Git. A fresh clone requires the matching corpus artifact or new labels for its own snapshot.

## Browser regression check

With Docker, Node.js, browser prerequisites, and the existing app image available, run `./scripts/test-browser.sh`. It launches a temporary Gradio instance with a controlled backend, verifies streaming/citations/errors, and removes its container afterward. It makes no provider calls. See [browser setup and scope](tests/browser/README.md).
