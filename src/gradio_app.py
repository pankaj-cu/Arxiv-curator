import json
import logging
import os
from html import escape
from typing import AsyncIterator

import gradio as gr
import httpx

logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
AVAILABLE_CATEGORIES = ["cs.AI", "cs.LG"]


def fetch_indexed_papers() -> list[dict]:
    """Get the actual searchable corpus for examples and the browser panel."""
    try:
        response = httpx.get(f"{API_BASE_URL}/hybrid-search/indexed-papers", timeout=10)
        response.raise_for_status()
        return response.json()["papers"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        logger.warning("Could not load indexed papers: %s", type(exc).__name__)
        return []


def format_indexed_papers(papers: list[dict]) -> str:
    if not papers:
        return "No searchable papers are available yet. Check the Airflow ingestion run or try Refresh."
    lines = [f"**{len(papers)} searchable papers right now.** Ask about a topic in one of these papers:"]
    for paper in papers:
        title = paper["title"]
        paper_id = paper["arxiv_id"]
        lines.append(f"- **{title}** ([arXiv:{paper_id}](https://arxiv.org/abs/{paper_id}))")
    lines.append("Questions about other papers may return 'not enough information' until those papers are ingested.")
    return "\n".join(lines)


def format_answer(answer: str, metadata: dict, final: bool = False) -> str:
    text = answer
    if not final:
        return text + "\n\n*Receiving answer; citations are provisional.*"
    text += f"\n\n**Search:** {metadata.get('search_mode', 'unknown')} · {metadata.get('chunks_used', 0)} passages"
    if metadata.get("fallback"):
        text += " · keyword fallback (embedding service unavailable)"
    if metadata.get("cache_hit"):
        text += " · cached"
    for citation in metadata.get("citations", []):
        title = escape(citation.get("title") or citation.get("arxiv_id", "Paper"))
        label = escape(citation["label"])
        excerpt = escape(citation.get("excerpt", ""))
        source = escape(citation.get("source", ""), quote=True)
        text += f'\n\n<details><summary>[{label}] {title}</summary>\n\n{excerpt}\n\n<a href="{source}">Open paper</a>\n\nCitation points to supplied evidence; claim support has not been independently reviewed.\n\n</details>'
    if metadata.get("invalid_citations"):
        text += "\n\nThe model produced unknown citation labels; the final answer was withheld."
    return text


async def stream_response(
    query: str, top_k: int = 3, use_hybrid: bool = True, model: str = DEFAULT_MODEL, categories: str = ""
) -> AsyncIterator[str]:
    """Render provisional text, then authoritative final answer and evidence."""
    if not query.strip():
        yield "Please enter a question."
        return
    category_list = [c.strip() for c in categories.split(",") if c.strip()] or None
    payload = {"query": query, "top_k": top_k, "use_hybrid": use_hybrid, "model": model, "categories": category_list}
    answer, metadata = "", {}
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            async with client.stream(
                "POST", f"{API_BASE_URL}/stream", json=payload, headers={"Accept": "text/event-stream"}
            ) as response:
                if response.status_code != 200:
                    yield f"Error: API returned status {response.status_code}"
                    return
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    try:
                        data = json.loads(line[6:])
                    except json.JSONDecodeError:
                        yield "Error: malformed response event; answer is incomplete."
                        return
                    if "error" in data:
                        yield f"Error: {data['error']}. No completed answer was produced."
                        return
                    metadata.update({k: v for k, v in data.items() if k != "chunk"})
                    if data.get("done"):
                        yield format_answer(data.get("answer", answer), metadata, final=True)
                        return
                    if "chunk" in data:
                        answer += data["chunk"]
                        yield format_answer(answer, metadata)
                yield "Error: the response stream ended before completion."
    except httpx.RequestError:
        yield "Connection error: the research API is unavailable."


def create_gradio_interface():
    """Create and configure the Gradio interface"""
    indexed_papers = fetch_indexed_papers()

    with gr.Blocks(
        title="arXiv Paper Curator - RAG Chat",
        theme=gr.themes.Soft(),
    ) as interface:
        gr.Markdown(
            """
            # 🔬 arXiv Paper Curator - RAG Chat
            
            Ask questions about the papers currently indexed below. This is a small local collection,
            not a search of every paper on arXiv. Answers include links to the source papers.
            """
        )

        with gr.Accordion("What can I ask? Browse indexed papers", open=True):
            corpus_output = gr.Markdown(value=format_indexed_papers(indexed_papers))
            refresh_papers = gr.Button("Refresh paper list")
            refresh_papers.click(
                fn=lambda: format_indexed_papers(fetch_indexed_papers()),
                outputs=corpus_output,
            )

        with gr.Row():
            with gr.Column(scale=3):
                query_input = gr.Textbox(
                    label="Your Question",
                    placeholder="What is the main contribution of one of the papers above?",
                    lines=2,
                    max_lines=5,
                )

            with gr.Column(scale=1):
                submit_btn = gr.Button("Ask Question", variant="primary", size="lg")

        with gr.Row():
            with gr.Column():
                with gr.Accordion("Advanced Options", open=False):
                    top_k = gr.Slider(
                        minimum=1,
                        maximum=10,
                        value=3,
                        step=1,
                        label="Number of chunks to retrieve",
                        info="More chunks = more context but slower generation",
                    )

                    use_hybrid = gr.Checkbox(
                        value=True,
                        label="Use hybrid search (BM25 + vector embeddings)",
                        info="Usually better results than keyword-only search",
                    )

                    model_choice = gr.Dropdown(
                        choices=[DEFAULT_MODEL],
                        allow_custom_value=True,
                        value=DEFAULT_MODEL,
                        label="LLM Model",
                        info="Larger models may give better answers but are slower",
                    )

                    categories = gr.Textbox(
                        label="arXiv Categories (optional)",
                        placeholder="cs.AI, cs.LG, cs.CL",
                        info="Comma-separated. Leave empty for all categories",
                    )

        response_output = gr.Markdown(
            label="Answer", value="Ask a question to get started!", height=400, elem_classes=["response-markdown"]
        )

        if indexed_papers:
            gr.Examples(
                examples=[
                    [f"What is the main contribution of the paper '{paper['title']}'?", 3, True, DEFAULT_MODEL, ""]
                    for paper in indexed_papers[:6]
                ],
                inputs=[query_input, top_k, use_hybrid, model_choice, categories],
            )

        # Handle submission
        submit_btn.click(
            fn=stream_response,
            inputs=[query_input, top_k, use_hybrid, model_choice, categories],
            outputs=[response_output],
            show_progress=True,
        )

        # Handle Enter key
        query_input.submit(
            fn=stream_response,
            inputs=[query_input, top_k, use_hybrid, model_choice, categories],
            outputs=[response_output],
            show_progress=True,
        )

        gr.Markdown(
            """
            ---
            
            For a different topic, ingest relevant arXiv papers first in Airflow. Category filters in Advanced
            Options can narrow the search further; leave them blank when exploring this small collection.
            """
        )

    return interface


def main():
    """Main entry point for the Gradio app"""
    print("🚀 Starting arXiv Paper Curator Gradio Interface...")
    print(f"📡 API Base URL: {API_BASE_URL}")

    interface = create_gradio_interface()

    # Launch the interface
    interface.launch(
        server_name="0.0.0.0",
        server_port=7861,  # Changed to avoid port conflict
        share=False,
        show_error=True,
        quiet=False,
    )


if __name__ == "__main__":
    main()
