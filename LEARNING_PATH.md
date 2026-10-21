# Start here: what this project does

This project is a research-paper assistant. It collects new arXiv papers, reads their PDFs, makes them searchable, and answers questions using passages from those papers. It is also a course in how the pieces of a production RAG system fit together. RAG means **retrieval-augmented generation**: retrieve relevant text first, then give that text to an AI model to write an answer.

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

It does **not** preload all of arXiv. The current Airflow DAG runs on weekdays at 06:00 UTC and fetches up to five `cs.AI` papers for its target date. After PDF parsing and indexing succeed, their passages remain in OpenSearch alongside earlier papers. The collection therefore grows through successful scheduled or manual runs. A paper stored only as metadata after a PDF failure is not searchable as full text.

Start with **“What can I ask? Browse indexed papers”** at the top of Gradio. That list comes from the live search index and shows the papers the assistant can actually use. Ask about a listed paper's main contribution, method, benchmark, or results; then follow its source link. A question about Mamba or another topic absent from the list can retrieve vaguely related passages, but the model should say the evidence is insufficient. This is a small course/demo corpus, not a general arXiv search product. The current UI does not accept an arbitrary paper URL or topic to ingest on demand; that would be a separate feature.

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

## Learn the code in the order data flows

| Stage | Question to answer | Start with |
| --- | --- | --- |
| 1. Infrastructure | Which services run, and why are they separate? | `compose.yml`, `src/main.py`, `src/config.py` |
| 2. Ingestion | How does a PDF become stored text? | `airflow/dags/arxiv_paper_ingestion.py`, `airflow/dags/arxiv_ingestion/fetching.py`, `src/services/metadata_fetcher.py`, `src/services/pdf_parser/` |
| 3. Search | How does a keyword query find passages? | `src/services/opensearch/`, `src/routers/hybrid_search.py` |
| 4. Hybrid retrieval | What do chunks and embeddings add to keyword search? | `src/services/indexing/`, `src/services/embeddings/`, `src/services/opensearch/` |
| 5. Answering | How are retrieved passages sent to Gemini? | `src/routers/ask.py`, `src/services/gemini/`, `src/gradio_app.py` |
| 6. Operations | How do caching and traces change repeated requests? | `src/services/cache/`, `src/services/langfuse/` |
| 7. Agent and concurrency | How can the system choose its own retrieval steps, and handle multiple requests? | `src/services/agents/`, `src/routers/agentic_ask.py`, `API_WORKERS` in `.env` |

Use the original `notebooks/week1` through `notebooks/week7` as the course's conceptual sequence. They describe the upstream Ollama version, so some imports, model names, and ports differ from this running Gemini adaptation. [CODESPACES.md](CODESPACES.md) explains those changes. You do not need to understand every file before moving to the next stage; at each stage, explain one input, one output, and one reason that component exists.

## When you reach concurrency

Three different ideas are present here. **Async I/O** lets one worker handle another request while waiting for a network call. **API workers** are separate Python processes; this stack currently runs two, so you can compare one versus two or four later. **Ingestion concurrency** controls how many PDF downloads or parses Airflow runs at once. These are different knobs. The last cell of the full-stack notebook measures concurrent search requests, and [CODESPACES.md](CODESPACES.md) shows how to vary the worker count without stopping the rest of the system.
