# arXiv Curator

An automated research-paper curator and question-answering system for arXiv `cs.AI` papers. It collects recent papers on a schedule, extracts text from their PDFs, indexes searchable passages, and answers questions with links to the papers used as evidence.

The problem it addresses is keeping a small, searchable collection of recent research without manually downloading and reading every paper. The assistant searches **papers already ingested into this project's index**. It does not search all of arXiv when a question arrives. Open the indexed-paper list in the UI to see the current scope before asking a question.

## Architecture

```mermaid
flowchart LR
    A[arXiv API and PDFs] --> B[Airflow ingestion DAG]
    B --> C[Docling PDF parsing]
    C --> D[(PostgreSQL papers and text)]
    D --> E[Chunking and Jina embeddings]
    E --> F[(OpenSearch keyword and vector index)]

    U[Gradio or Telegram user] --> G[FastAPI]
    G --> H[(Redis answer cache)]
    H --> G
    G --> F
    F --> G
    G --> I[Gemini answer generation]
    I --> G
    G --> K[LangGraph agentic workflow]
    K --> F
    K --> I
    G --> U
    G --> J[Langfuse request traces]
```

Airflow runs the ingestion DAG on weekdays at **06:00 UTC** while the stack is online. Its tasks set up the run, fetch and parse papers, index their passages, generate a report, and clean up temporary files. The scheduled fetch targets recent `cs.AI` submissions; `ARXIV__MAX_RESULTS` limits how many papers it requests. Successful runs add to the existing index. A paper whose PDF cannot be parsed may be stored as metadata but will not contribute full-text passages.

For each question, FastAPI checks the answer cache, retrieves passages with BM25 keyword search or hybrid keyword/vector search, and asks Gemini to answer from those passages. The standard and streaming endpoints record their steps in Langfuse. A separate LangGraph-based agentic endpoint can decide when to retrieve, grade results, and rewrite a query before answering. OpenSearch Dashboards exposes the search index; JupyterLab contains experiments for inspecting the system and its concurrency behavior.

## Run it

You need Git, Docker with the Compose plugin, Bash, Python 3 for environment setup, a Gemini API key, and a Jina API key. The full stack is substantial: allow roughly 16 GB of RAM and enough disk space for Docker images, data volumes, and Docling models. See [RUN_GUIDE.md](RUN_GUIDE.md) for desktop and Codespace setup details.

```bash
git clone https://github.com/pankaj-cu/Arxiv-curator.git
cd Arxiv-curator
cp .env.example .env
python3 scripts/init_env.py
```

In your local `.env`, set `GEMINI_API_KEY` and `JINA_API_KEY`. Set `TELEGRAM__ENABLED=false` unless you have also configured `TELEGRAM__BOT_TOKEN`. Keep `.env` private; the setup script fills the other empty local secrets.

```bash
./scripts/start.sh
docker compose ps
```

The start script builds missing application images and reuses them on later starts. Use `./scripts/start.sh --build` after changing Dockerfiles or dependencies. On a fresh installation, the search index is empty until the first ingestion run finishes. In Airflow, enable `arxiv_paper_ingestion` and trigger a manual run with:

```json
{"latest": true, "max_results": 2}
```

Enter that JSON in Airflow's **Trigger DAG** configuration, not in a terminal. Wait for `fetch_daily_papers` and `index_papers_hybrid` to succeed, then browse the indexed papers in Gradio and ask about one of them.

| Interface | Local address | What to inspect |
| --- | --- | --- |
| Gradio | <http://localhost:7861> | Indexed-paper browser and question-answering UI |
| FastAPI docs | <http://localhost:8000/docs> | Request and response schemas; try the API |
| Airflow | <http://localhost:8080> | Ingestion DAG runs and task logs |
| Langfuse | <http://localhost:3001> | Traces from question-answering requests |
| OpenSearch Dashboards | <http://localhost:5601> | Search index through Dev Tools |
| JupyterLab | <http://localhost:8888> | Full-stack experiments and notebooks |

Airflow, Langfuse, and Jupyter credentials are generated in your local `.env`. In Codespaces, open these ports from the **Ports** panel. In OpenSearch Dashboards, use **Dev Tools** and run `GET _cat/indices?v` or `GET arxiv-papers-chunks/_count`; its home screen does not automatically display indexed data.

## Explore the API

The interactive reference at `/docs` is the source of truth for all request fields. These are the main endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/live` | API process liveness |
| `GET /api/v1/hybrid-search/indexed-papers` | List papers available for questions |
| `POST /api/v1/hybrid-search/` | Search indexed passages |
| `POST /api/v1/ask` | Answer using retrieved passages and citations |
| `POST /api/v1/stream` | Stream an answer to the client |
| `POST /api/v1/ask-agentic` | Run the agentic retrieval workflow |
| `POST /api/v1/feedback` | Record feedback for a traced answer |

For example, after ingestion, ask a question about a paper shown in the indexed-paper browser:

```bash
curl -sS http://localhost:8000/api/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is the main contribution of LIBERO-PeRM?","top_k":3,"use_hybrid":true}'
```

The answer is grounded in retrieved passages and includes paper source URLs. Questions outside the indexed collection may return insufficient evidence. Use `GET /api/v1/hybrid-search/indexed-papers` to check the collection rather than assuming every arXiv paper is available.

## Code map

For the engineering practices you can reuse in other applications—module boundaries, dependency injection, transactions, testing, concurrency, and delivery—read [SOFTWARE_ENGINEERING_PLAYBOOK.md](SOFTWARE_ENGINEERING_PLAYBOOK.md). It includes a small expense-approval example and an explicit review of practices in this repository that should be improved.

| Area | Start here |
| --- | --- |
| Service composition and configuration | [`compose.yml`](compose.yml), [`src/config.py`](src/config.py), [`src/main.py`](src/main.py) |
| Scheduled ingestion | [`airflow/dags/arxiv_paper_ingestion.py`](airflow/dags/arxiv_paper_ingestion.py), [`airflow/dags/arxiv_ingestion/`](airflow/dags/arxiv_ingestion/) |
| arXiv fetching and PDF parsing | [`src/services/arxiv/`](src/services/arxiv/), [`src/services/metadata_fetcher.py`](src/services/metadata_fetcher.py), [`src/services/pdf_parser/`](src/services/pdf_parser/) |
| Chunking, embeddings, and search | [`src/services/indexing/`](src/services/indexing/), [`src/services/embeddings/`](src/services/embeddings/), [`src/services/opensearch/`](src/services/opensearch/), [`src/routers/hybrid_search.py`](src/routers/hybrid_search.py) |
| Answer generation and UI | [`src/routers/ask.py`](src/routers/ask.py), [`src/services/gemini/`](src/services/gemini/), [`src/gradio_app.py`](src/gradio_app.py) |
| Agentic answering | [`src/routers/agentic_ask.py`](src/routers/agentic_ask.py), [`src/services/agents/`](src/services/agents/) |
| Caching, traces, and Telegram | [`src/services/cache/`](src/services/cache/), [`src/services/langfuse/`](src/services/langfuse/), [`src/services/telegram/`](src/services/telegram/) |

The API's `async` handlers, its `API_WORKERS` process count, and Airflow's ingestion concurrency are separate controls. To inspect them with the whole stack running, follow [LEARNING_PATH.md](LEARNING_PATH.md) and [`notebooks/fullstack_codespaces.ipynb`](notebooks/fullstack_codespaces.ipynb). Other notebooks remain as archived experiments; use the full-stack notebook for this running configuration.

## Operations

Use `docker compose ps` to check service health and `docker compose logs --tail=100 <service>` to investigate a failure. Stop with `docker compose down`; named volumes retain indexed papers and service data. Restart with `./scripts/start.sh`. Avoid `docker compose down -v` unless you intend to delete those volumes and re-ingest papers.

For a step-by-step first run, use [RUN_GUIDE.md](RUN_GUIDE.md). For Codespace ports, networking, and resource notes, use [CODESPACES.md](CODESPACES.md).


## Evaluation and evidence

Answers now cite retrieved passages with `[E1]` labels and expandable excerpts in Gradio. The API validates that each label refers to evidence supplied for that answer. Citation records distinguish identity validity from semantic claim support, which remains unassessed until reviewed. Inspect a current passage through `GET /api/v1/hybrid-search/evidence/{evidence_id}?arxiv_id={paper-id}`.

The [evaluation guide](evals/README.md) covers frozen evidence, BM25/hybrid/agentic comparisons, MRR/Recall/nDCG, human answer review, failure tests, and one/two-worker experiments. Run the offline checks with `./scripts/test-container.sh -q`; use `--ingestion` for parser/metadata checks in the Airflow image. [Recorded validation](evals/reports/VALIDATION.md) includes the performance measurements and remaining quality-review work. The 30-question pilot currently has draft, partial relevance labels; its scores are provisional.
