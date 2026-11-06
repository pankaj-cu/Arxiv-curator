"""Run against an isolated frozen index. Live model calls require explicit flags."""

import argparse
import asyncio
import hashlib
import json
import os
import platform
import subprocess
import time
from pathlib import Path

from opensearchpy.helpers import bulk
from src.config import get_settings
from src.routers.ask import finalize_answer
from src.services.agents.factory import make_agentic_rag_service
from src.services.async_io import run_search
from src.services.embeddings.factory import make_embeddings_service
from src.services.evidence import prepare_evidence
from src.services.gemini.factory import make_gemini_client
from src.services.opensearch.factory import make_opensearch_client_fresh

from evals.dataset import load_dataset
from evals.metrics import percentile, retrieval_metrics


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or "unavailable"
    except FileNotFoundError:
        return os.getenv("EVAL_GIT_COMMIT", "unavailable")


def isolated_index(manifest, rows):
    client = make_opensearch_client_fresh()
    name = "rag-eval-" + manifest["version"][:16]
    if name == client.index_name:
        raise ValueError("Evaluation cannot use live index")
    if client.client.indices.exists(index=name):
        mapping = client.client.indices.get_mapping(index=name)[name]["mappings"]
        if mapping.get("_meta", {}).get("corpus_version") != manifest["version"]:
            raise ValueError("Existing evaluation index has a different corpus")
        if client.client.count(index=name)["count"] != len(rows):
            raise ValueError("Incomplete evaluation index; remove only that index and re-import")
    else:
        settings = {
            k: v
            for k, v in manifest["settings"].items()
            if k in ("number_of_shards", "number_of_replicas", "knn", "knn.space_type", "analysis")
        }
        mapping = {**manifest["mapping"], "_meta": {"corpus_version": manifest["version"]}}
        client.client.indices.create(index=name, body={"settings": settings, "mappings": mapping})
        bulk(
            client.client,
            (
                {"_index": name, "_id": row["evidence_id"], "_source": {k: v for k, v in row.items() if k != "evidence_id"}}
                for row in rows
            ),
            refresh=True,
        )
        client.client.indices.put_settings(index=name, body={"index.blocks.write": True})
    client.index_name = name
    return client


async def evaluate(args):
    manifest, rows, questions = load_dataset(args.corpus, args.questions, args.include_draft, args.split)
    if not questions:
        raise ValueError("No approved questions; complete review or explicitly use --include-draft for a provisional run")
    if args.question_ids:
        questions = [q for q in questions if q["id"] in args.question_ids]
    questions = questions[: args.limit]
    if ("agentic" in args.strategies or args.answers) and not args.allow_live:
        raise ValueError("Generation/agent evaluation requires --allow-live")
    if ("agentic" in args.strategies or args.answers) and len(questions) > args.max_live_questions:
        raise ValueError("Live question cap exceeded")
    live_calls_upper = len(questions) * sum(5 if strategy == "agentic" else int(args.answers) for strategy in args.strategies)
    if live_calls_upper > args.max_live_calls:
        raise ValueError("Conservative model-call budget exceeded")
    search = isolated_index(manifest, rows)
    settings = get_settings()
    embeddings = make_embeddings_service()
    gemini = make_gemini_client()
    results = [json.loads(l) for l in (args.output / "results.jsonl").read_text().splitlines()] if args.summarize_existing else []
    stopped_reason = None
    corpus = {row["evidence_id"]: row for row in rows}
    start_run = time.perf_counter()
    try:
        for question in [] if args.summarize_existing else questions:
            for strategy in args.strategies:
                started = time.perf_counter()
                record = {
                    "question_id": question["id"],
                    "question": question["question"],
                    "strategy": strategy,
                    "review_status": question["review_status"],
                    "expected_abstention": question["expected_abstention"],
                    "expected_facts": question["expected_facts"],
                    "quality": None,
                    "cost_usd": None,
                    "corpus_version": manifest["version"],
                }
                try:
                    async with asyncio.timeout(args.timeout):
                        if strategy == "agentic":
                            agent = make_agentic_rag_service(search, gemini, embeddings, top_k=args.k, use_hybrid=True)
                            output = await agent.ask(question["question"])
                            ranked = output["evidence_ids"]
                            record.update(output)
                            record["cumulative_evidence_ids"] = list(
                                dict.fromkeys(e for r in output["retrieval_rounds"] for e in r["evidence_ids"])
                            )
                            record["cumulative_retrieval"] = retrieval_metrics(
                                record["cumulative_evidence_ids"],
                                question["relevance"],
                                max(1, len(record["cumulative_evidence_ids"])),
                            )
                        else:
                            vector = await embeddings.embed_query(question["question"]) if strategy == "hybrid" else None
                            hits = await run_search(
                                search.search_unified,
                                query=question["question"],
                                query_embedding=vector,
                                size=args.k,
                                use_hybrid=strategy == "hybrid",
                            )
                            chunks = prepare_evidence(hits["hits"])
                            record.update(search_mode=strategy, fallback=False)
                            ranked = [c["evidence_id"] for c in chunks]
                            record["ranked_scores"] = [c.get("score") for c in chunks]
                            if args.answers:
                                prompt = gemini.prompt_builder.create_rag_prompt(question["question"], chunks)
                                response = await gemini.generate(settings.gemini_model, prompt)
                                output = finalize_answer(
                                    question["question"],
                                    response["response"],
                                    chunks,
                                    [],
                                    strategy,
                                    usage=response["usage_metadata"],
                                )
                                record.update(output.model_dump())
                        record["ranked_evidence_ids"] = ranked
                        record["retrieval"] = {
                            str(k): retrieval_metrics(ranked, question["relevance"], k) for k in (1, 3, 5, 10) if k <= args.k
                        }
                        paper_qrels = {p: 1 for p in question["relevant_papers"]}
                        record["paper_coverage"] = retrieval_metrics(
                            [corpus[e]["arxiv_id"] for e in ranked if e in corpus], paper_qrels, args.k
                        )["recall"]
                        usage = record.get("usage", {})
                        input_tokens = usage.get("input_tokens", usage.get("prompt_tokens"))
                        output_tokens = usage.get("output_tokens", usage.get("completion_tokens"))
                        if (
                            args.input_rate is not None
                            and args.output_rate is not None
                            and input_tokens is not None
                            and output_tokens is not None
                            and usage.get("complete", True)
                        ):
                            record["cost_usd"] = (input_tokens * args.input_rate + output_tokens * args.output_rate) / 1e6
                        record["ok"] = True
                except Exception as exc:
                    record.update(
                        ok=False,
                        error=type(exc).__name__,
                        provider_status=getattr(exc, "provider_status", None),
                        usage=getattr(exc, "usage", {}),
                    )
                    if strategy == "agentic" or args.answers:
                        # Stop after a provider/agent failure rather than spending the rest of the budget.
                        stopped_reason = "live_failure"
                record["latency_seconds"] = time.perf_counter() - started
                results.append(record)
                print(json.dumps({k: record[k] for k in ("question_id", "strategy", "ok", "latency_seconds")}), flush=True)
                # Preserve partial results on interruption.
                args.output.mkdir(parents=True, exist_ok=True)
                (args.output / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results))
                if time.perf_counter() - start_run > args.max_seconds:
                    stopped_reason = "runtime_budget"
                if stopped_reason:
                    break
            if stopped_reason:
                break
    finally:
        await embeddings.close()
        search.client.close()
    summary = {
        "corpus_version": manifest["version"],
        "model": settings.gemini_model,
        "python": platform.python_version(),
        "prompt_revision": gemini.prompt_builder.revision(),
        "dataset_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "model_call_upper_bound": live_calls_upper,
        "output_token_cap_per_call": 2048,
        "git_commit": git_commit(),
        "stopped_reason": stopped_reason,
        "split": args.split,
        "provisional": any(q["review_status"] != "approved" for q in questions),
        "question_count": len(questions),
        "strategies": {},
        "quality": "awaiting human review",
        "estimated_token_rates_per_million": {"input": args.input_rate, "output": args.output_rate},
        "cost_scope": "generation tokens only; embedding and infrastructure costs not included",
        "retrieval_note": "Unjudged results get zero gain for this provisional calculation; partial labels can underestimate recall/relevance.",
    }
    for strategy in args.strategies:
        selected = [r for r in results if r["strategy"] == strategy]
        good = [r for r in selected if r["ok"]]
        summary["strategies"][strategy] = {
            "attempts": len(selected),
            "failures": len(selected) - len(good),
            "latency_p50_seconds": percentile([r["latency_seconds"] for r in good], 0.5),
            "latency_p95_seconds": percentile([r["latency_seconds"] for r in good], 0.95),
            "latency_sample_count": len(good),
            "small_sample": len(good) < 100,
            "retrieval": {},
        }
        for k in (1, 3, 5, 10):
            if k > args.k:
                continue
            vals = [r["retrieval"][str(k)] for r in good if r["retrieval"][str(k)]["recall"] is not None]
            summary["strategies"][strategy]["retrieval"][str(k)] = {
                "answerable_count": len(vals),
                **{m: sum(v[m] for v in vals) / len(vals) if vals else None for m in ("mrr", "recall", "ndcg")},
            }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2))
    reviews = [
        {
            "question_id": r["question_id"],
            "strategy": r["strategy"],
            "reviewer": None,
            "correct_facts": None,
            "total_expected_facts": len(r["expected_facts"]),
            "supported_claims": None,
            "total_claims": None,
            "supported_citations": None,
            "total_citations": None,
            "cited_factual_claims": None,
            "abstention_correct": None,
            "notes": "",
        }
        for r in results
        if r.get("answer")
    ]
    (args.output / "review-template.jsonl").write_text("".join(json.dumps(r) + "\n" for r in reviews))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--corpus", type=Path, default=Path("evals/local/corpus"))
    p.add_argument("--questions", type=Path, default=Path("evals/questions.jsonl"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--strategies", nargs="+", choices=["bm25", "hybrid", "agentic"], default=["bm25", "hybrid"])
    p.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    p.add_argument("--include-draft", action="store_true")
    p.add_argument("--question-ids", nargs="+")
    p.add_argument(
        "--summarize-existing", action="store_true", help="Rebuild reports from existing results without provider calls"
    )
    p.add_argument("--answers", action="store_true")
    p.add_argument("--allow-live", action="store_true")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--max-live-questions", type=int, default=3)
    p.add_argument("--max-live-calls", type=int, default=30)
    p.add_argument("--max-seconds", type=int, default=600)
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--k", type=int, choices=[1, 3, 5, 10], default=10)
    p.add_argument("--input-rate", type=float)
    p.add_argument("--output-rate", type=float)
    args = p.parse_args()
    if not 1 <= args.limit <= 30 or not 1 <= args.max_live_questions <= 30:
        p.error("limit 1..30; live question cap 1..30")
    asyncio.run(evaluate(args))
