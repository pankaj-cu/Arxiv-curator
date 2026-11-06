# Start here: what this project does

To study the software engineering independently of the research-paper domain, use [SOFTWARE_ENGINEERING_PLAYBOOK.md](SOFTWARE_ENGINEERING_PLAYBOOK.md). It covers reusable coding and testing patterns, a worked example in another domain, and the limitations of the current implementation.

This project is a research-paper assistant. It collects new arXiv papers, reads their PDFs, makes them searchable, and answers questions using passages from those papers. RAG means **retrieval-augmented generation**: retrieve relevant text first, then give that text to an AI model to write an answer.

One paper travels through the system like this:

```text
arXiv paper and PDF
  → Airflow schedules the job
  → Docling extracts text from the PDF
  → PostgreSQL stores the paper and extracted text
  → the chunker splits text into smaller passages
  → Jina turns passages into numeric embeddings
  → OpenSearch stores passages for keyword and vector search
  → FastAPI retrieves passages for a user's question
  → Gemini writes an answer grounded in those passages
  → Gradio or Telegram displays it
```

Redis caches repeated answers. Langfuse records the steps and timing of each answer. OpenSearch Dashboards lets you inspect search data. Jupyter notebooks are experiments and lessons; they are not required to keep the application running. Docker Compose starts the services together.

## Which papers can it answer questions about?

It does **not** preload all of arXiv. The current Airflow DAG runs on weekdays at 06:00 UTC and requests a limited number of `cs.AI` papers for its target date; `ARXIV__MAX_RESULTS` in `.env` controls the scheduled limit. After PDF parsing and indexing succeed, their passages remain in OpenSearch alongside earlier papers. The collection therefore grows through successful scheduled or manual runs. A paper stored only as metadata after a PDF failure is not searchable as full text.

Start with **“What can I ask? Browse indexed papers”** at the top of Gradio. That list comes from the live search index and shows the papers the assistant can actually use. Ask about a listed paper's main contribution, method, benchmark, or results; then follow its source link. A question about Mamba or another topic absent from the list can retrieve vaguely related passages, but the model should say the evidence is insufficient. This is a bounded local collection, not a general arXiv search product. The current UI does not accept an arbitrary paper URL or topic to ingest on demand; that would be a separate feature.

## Your first 30 minutes

The stack is already running in this Codespace. Open ports from the **Ports** panel, not by guessing a public URL.

1. Open **Gradio, port 7861**. Ask: `What is LIBERO-PeRM?` This is the final product: a question goes in and an answer with a paper source comes out. Do not worry yet about the code.
2. Open **FastAPI docs, port 8000, path `/docs`**. Find `POST /api/v1/ask`. This is the HTTP endpoint that Gradio calls. Expand its request and response examples. An API is just a defined way for one program to request work from another.
3. Open **Airflow, port 8080**. Find the `arxiv_paper_ingestion` DAG and inspect its latest successful run. Its tasks show the earlier half of the journey: setup, fetch and parse, index, report, cleanup. A DAG is a directed sequence of scheduled tasks.
4. Open **Langfuse, port 3001**. Find the trace created by your question. A trace is a timeline of what happened inside one request: embedding, retrieval, prompt, and generation.

Passwords for Airflow and Langfuse are in your local `.env`; keep that file private. [CODESPACES.md](CODESPACES.md) lists the exact variable names and ports.

Now you have seen the output, the API call, the data pipeline, and the trace. Only then open [the full-stack experiment notebook](notebooks/fullstack_codespaces.ipynb). Run one cell at a time and predict what you expect before looking at the output.

## Other places to look

The four stops above are the quickest tour, not the full list of interfaces. After a successful ingestion run, these show you more of the system:

| Open from the Codespaces Ports panel | What to inspect |
| --- | --- |
| **OpenSearch Dashboards, port 5601** | Open **Dev Tools** and run `GET _cat/indices?v` to see the search indexes. The paper index contains searchable passages created by the Airflow indexing task. |
| **JupyterLab, port 8888** | Use the `JUPYTER_TOKEN` from `.env` and open `notebooks/fullstack_codespaces.ipynb`. Its cells compare keyword and hybrid search, call the answering API, and explore concurrent requests. |
| **MinIO console, port 9091** | Inspect object storage used by Langfuse. Its login values are `LANGFUSE_MINIO_ACCESS_KEY` and `LANGFUSE_MINIO_SECRET_KEY` in `.env`. This is optional for the first lessons. |

OpenSearch itself also exposes an HTTP API on **port 9200**; Dashboards is the visual interface for it. PostgreSQL, Redis, and ClickHouse run behind the scenes and have no separate web page in this stack. Telegram is a bot in the Telegram app when enabled, not a browser page. Keep all forwarded ports private.

## How to study it deeply

Keep the whole stack running. Pick **one paper from the live indexed-paper list** and use its title or arXiv ID throughout the exercises. Follow that paper from Airflow into PostgreSQL and OpenSearch, then follow one question about it from Gradio into FastAPI, retrieval, Gemini, and Langfuse. This gives every file a concrete job.

For each component, record five things in your own notes: **input, output, code entry point, state it reads or writes, and what happens if it fails**. Before opening a function, predict what it does; afterward, confirm your prediction with a log, API response, trace, database row, or search result. Move on when you can explain the behavior without reading the file.

### 1. Product boundary and one complete request

Open `GET /api/v1/hybrid-search/indexed-papers` in FastAPI docs, select one listed paper, and ask about it in Gradio. Ask an unrelated question too. Explain why the first has evidence and the second may not: the API retrieves from the **local index**, not live arXiv. Trace the path through `src/gradio_app.py`, `src/routers/ask.py`, and `src/schemas/api/ask.py`. Check that the answer's source URL corresponds to a retrieved paper.

**Checkpoint:** Draw `browser → Gradio → FastAPI → search → Gemini → browser`, and say what data crosses each arrow.

### 2. Containers, startup, and configuration

Read `compose.yml`, `scripts/start.sh`, `src/config.py`, and `src/main.py`. Run `docker compose ps`, `docker stats --no-stream`, and `df -h .`. Identify which containers hold persistent data, which images are shared, which ports are browser interfaces, and why stopping a container does not erase its named volume. Locate the API startup health check and the `API_WORKERS` setting.

**Checkpoint:** Explain why Docker can run 15 containers on this Codespace, why building them needs more disk than restarting them, and what `docker compose down -v` would remove.

### 3. Airflow ingestion and PDF parsing

Open a **successful** `arxiv_paper_ingestion` run in Airflow. Follow `setup_environment → fetch_daily_papers → index_papers_hybrid → generate_daily_report → cleanup_temp_files`. Read `airflow/dags/arxiv_paper_ingestion.py`, `airflow/dags/arxiv_ingestion/fetching.py`, `src/services/arxiv/client.py`, `src/services/metadata_fetcher.py`, and `src/services/pdf_parser/`. Find your paper's arXiv ID in the fetch-task log. Note the difference between downloaded metadata, a parsed PDF, and an indexed paper. A skipped or oversized PDF may still leave metadata in PostgreSQL.

**Checkpoint:** Explain the weekday schedule, manual run configuration, retries, and why Airflow's task graph is separate from a user asking a question.

### 4. PostgreSQL, chunking, and indexing

Read `src/models/paper.py`, `src/repositories/paper.py`, `src/services/indexing/text_chunker.py`, `src/services/indexing/hybrid_indexer.py`, and `airflow/dags/arxiv_ingestion/indexing.py`. In the full-stack notebook, inspect the database and OpenSearch cells for your chosen paper. In OpenSearch Dashboards Dev Tools, run `GET arxiv-papers-chunks/_count`. Compare one database paper row with several indexed chunks: PostgreSQL stores paper metadata and parsed text; OpenSearch stores searchable passages and their embeddings.

**Checkpoint:** Explain why a long PDF is split, what chunk overlap does, and why one paper produces many search documents.

### 5. Keyword, vector, and hybrid retrieval

Run the BM25 and hybrid search cells in `notebooks/fullstack_codespaces.ipynb` for the **same query**. Read `src/routers/hybrid_search.py`, `src/services/opensearch/query_builder.py`, `src/services/opensearch/client.py`, `src/services/opensearch/index_config_hybrid.py`, and `src/services/embeddings/jina_client.py`. Identify where the query embedding is made, where keywords are matched, and where the result lists are combined. Compare the returned titles and chunks; do not assume the ranking must change for every query.

**Checkpoint:** Explain BM25, embeddings, and reciprocal-rank fusion in plain language, plus what the API does when query embedding fails.

### 6. Answer generation, streaming, and citations

Read `src/routers/ask.py`, `src/services/gemini/client.py`, and `src/services/gemini/prompts.py`. Compare `POST /api/v1/ask` with `POST /api/v1/stream` using the notebook. Trace one request through cache lookup, retrieval, prompt construction, generation, source collection, and response serialization. Inspect the streaming response events in the notebook and identify where the final answer and source URLs are sent.

**Checkpoint:** Explain why Gemini receives selected passages rather than the entire database, and what prevents an unrelated question from having a well-supported answer.

### 7. Redis cache and Langfuse traces

Ask the **exact same request twice** in the notebook. Compare timing and the API logs. Read `src/services/cache/` and `src/services/langfuse/`, then inspect the two requests in Langfuse **Tracing** with a time range that includes them. A cache hit can skip embedding, search, and generation; its trace will therefore look different. Change one request field and predict whether it will reuse the cache.

**Checkpoint:** Explain what is cached, what a trace records, and how you would diagnose a slow answer or a missing trace.

### 8. Agentic workflow and Telegram

Compare `POST /api/v1/ask` with `POST /api/v1/ask-agentic` for one in-scope and one clearly out-of-scope question. Read `src/routers/agentic_ask.py`, `src/services/agents/agentic_rag.py`, `src/services/agents/state.py`, and the node functions in `src/services/agents/nodes/`. Draw the graph's guardrail, retrieval, grading, rewriting, and generation routes. Then read `src/services/telegram/` to see how the optional bot forwards requests to the API; a Telegram token is not needed to study that code.

**Checkpoint:** Explain when the agent takes a different route from the ordinary RAG endpoint and which steps add API calls, latency, or cost.

### 9. Async I/O, threads, workers, and ingestion concurrency

Study four distinct mechanisms in this repository:

| Mechanism | Where to see it | What it controls |
| --- | --- | --- |
| `async` / `await` | `src/routers/ask.py`, API clients | Awaited operations can yield the event loop; synchronous calls inside an async handler still block it |
| Thread offload | `asyncio.to_thread` in `src/services/pdf_parser/parser.py` | Running the synchronous Docling parser away from the event loop |
| API workers | `API_WORKERS` in `.env` and `compose.yml` | Separate Uvicorn processes serving requests |
| Ingestion limits | `asyncio.Semaphore` in `src/services/metadata_fetcher.py`; `AIRFLOW_PARALLELISM` | Simultaneous PDF downloads/parses and Airflow tasks |

Run the final concurrency cell of `notebooks/fullstack_codespaces.ipynb`. Then follow [CODESPACES.md](CODESPACES.md) to compare `API_WORKERS=1` and `API_WORKERS=2` while keeping the other services running. Record response time and memory for both, using the same query and request count. Distinguish cache hits from uncached work when interpreting the result. More workers are not automatically faster on a small machine.

**Checkpoint:** Explain why two workers are two processes, why `asyncio.to_thread` is a thread, why the Airflow download limit is neither of those, and identify one synchronous call inside an async route.

### 10. Operations and design review

Read `src/routers/ping.py`, `src/dependencies.py`, `scripts/check_network.sh`, and `CODESPACES.md`. Use `docker compose ps`, `docker compose logs --tail=100 api`, Airflow task logs, Langfuse traces, and OpenSearch Dev Tools to diagnose a real slow or failed request. Sketch how you would add a paper-on-demand feature, improve retrieval quality, or scale ingestion without losing the existing pipeline. Keep any experiments small enough for the Codespace disk and API quotas.

**Checkpoint:** Give a five-minute explanation of the system from ingestion to answer, then answer: “What papers can it answer from?”, “Why both PostgreSQL and OpenSearch?”, “What happens when parsing fails?”, “Why Redis?”, “Why Langfuse?”, and “How do worker processes differ from async tasks?”

The full-stack notebook is the executable companion for this running Gemini stack. Older notebooks under `notebooks/week1` through `notebooks/week7` can provide extra background, but some cells describe an earlier provider and configuration. Check imports and endpoints before running them; use the current source files above when they disagree.

## Experiments for the evaluation and reliability upgrades

Follow these after you can explain a normal uncached request. Commands and recorded results are in [the evaluation guide](evals/README.md) and [validation report](evals/reports/VALIDATION.md).

1. **Evidence identity:** Read `src/services/evidence.py`. Ask a question, find an `[E1]` record, and resolve it through the evidence endpoint. Explain why changing text or paper version changes its ID while changing OpenSearch's document ID does not.
2. **Ranking quality:** Read `evals/metrics.py` and its hand-calculated tests. Calculate MRR/Recall/nDCG for a relevant passage at rank three yourself. Compare BM25/hybrid using the same snapshot; identify one useful but unjudged passage before interpreting the pilot scores.
3. **Citation support:** Open `evals/local/REVIEW_WORKSHEET.md`. Check an expected fact and the generated claim against the actual excerpt. Explain how a citation can be valid while failing to support the attached claim. Leave support unassessed until reviewed.
4. **Async and cancellation:** Read `src/services/async_io.py` and `test_async_io.py`. Follow the semaphore, `to_thread`, `shield`, and cancellation test. Predict what happens when a client disconnects while OpenSearch is still waiting on its socket.
5. **Failures:** Read the exact API assertions in `tests/api/routers/test_ask.py`. Distinguish a Redis failure, embedding fallback, search outage, empty evidence, generation error, quota error, and cut-off stream. Run the tests; no live service needs to be broken.
6. **Concurrency:** Run the bounded matrix when resource headroom permits. Compare the blocking/offload cells with one worker first, then two. Explain why a faster controlled test does not establish a faster Gemini model or better answer quality.
7. **Agent accounting:** Inspect `retrieval_rounds` and the final `evidence_ids`. Compare final-context ranking with cumulative coverage and count guardrail/grading/rewrite calls in usage. Read the saved provider failures as part of the result.

The cache now uses async Redis. API/agent OpenSearch reads use bounded thread offload, so study that code when looking for the relationship between blocking libraries and async routes. Final acceptance still requires reviewed labels/answers, the paused agent cases, and a held-out evaluation after development decisions are locked.
