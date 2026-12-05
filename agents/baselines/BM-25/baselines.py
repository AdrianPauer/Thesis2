import argparse
import json
import os
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
import pandas as pd
from openai import OpenAI
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from sklearn.metrics import average_precision_score, classification_report, roc_auc_score
from smolagents import CodeAgent, OpenAIModel, tool

# ==============================================================================
# 1. CONFIGURATION & PROMPTS
# ==============================================================================
INFRA_API_KEY = "sk-e9ab998f04c3407ab0f5a7dda0b84cfd"
INFRA_BASE_URL = "https://llm.ai.e-infra.cz/v1/"

# Map shorthand names to e-INFRA CZ model IDs (you can also pass full model IDs directly via --models)
MODEL_ALIASES = {
    "qwen": "qwen3.8-27b",
    "kimi": "kimi-k3",
    "glm": "glm-5.3-flash",
}
DEFAULT_MODELS = ["qwen", "kimi", "glm"]
DEFAULT_DENSE_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

ACTIVE_RETRIEVER = None
ORACLE_GOLD: dict[str, Any] | None = None
ORACLE_RNG = random.Random(42)

ZERO_SHOT_SYSTEM_PROMPT = """You are a fact-checking narrative classification and retrieval query generation system.
Given a social media post and its image description, perform two tasks in a single pass without external tools:

1. **Zero-Shot Match Classification (`MATCH`):** Determine whether the post makes an identifiable, check-worthy factual claim that likely corresponds to a known debunked narrative or misinformation trope (`true` or `false`).
2. **Database Search Query Generation (`DB_QUERY`):** Extract the core underlying factual claim—stripping away sarcasm, hashtags, emojis, and emotional framing—and rewrite it as a concise, literal search query suitable for querying a vector/keyword database of fact-checked claims (`search_debunk_db`).

Output Rules:
- Respond ONLY with a valid JSON object matching the exact schema below.
- Do not include markdown fences, explanations, or extra text outside the JSON object.

Required JSON Schema:
{
  "MATCH": boolean,
  "DB_QUERY": "string",
  "REASON": "string"
}"""

TASK_TEMPLATE = """You match new social media posts against a database of posts that have \
already been fact-checked, to find out if a post repeats a known false or misleading claim.
 
Policy:
- First, mentally extract the core factual claim from the post below (ignore sarcasm, \
hashtags, emotional tone, emojis).
- You are provided with tools : search_debunk_db(query: str) -> list, which searches a local database \
and web search tool, which allows you to search the web for relevant information.

- Judge each candidate according to its debunk_text on whether it addresses the SAME \
underlying claim as the input post -- not just whether it's topically related.
- If no candidate is a genuine match, reformulate your query (different phrasing, a more \
literal statement of the claim). Never use the same query twice.

- The debunk_id you report MUST be copied exactly, character-for-character, from a \
debunk_id field in a search_debunk_db result you actually received. Never invent, guess, \
shorten, or modify a debunk_id.

- If nothing genuinely matches after your searches, say so explicitly and give no debunk_id.
- Confidence is always the number between 0 and 1, represents how confident you are about the match.
- Always return final answer as a valid dictionary with appropriate keys.

 
You must ALWAYS respond by writing Python code in a fenced code block, and finish by calling
final_answer(...) with your result -- never answer in plain text outside a code block.
 
Example of the correct response format:
 
Thought: I'll search for the core factual claim, stripping out the emotional framing.
```py
results = search_debunk_db(query="core factual claim goes here")
print(results)
```
 
Then, after seeing the results, your NEXT step should look like:
 
Thought: The top result addresses the same claim, so I'll give my final answer.
```py
final_answer({
    "MATCH": True,
    "DEBUNK_ID": "<debunk_id from the tool result above>",
    "RANKED_DEBUNK_IDS": ["debunk_104", "debunk_219", "debunk_305", "debunk_412", "debunk_501"],
    "REASON": "<reason>",
    "CONFIDENCE": 0.95
})
```
 
If nothing matched:
```py
final_answer({
    "MATCH": False,
    "DEBUNK_ID": None,
    "RANKED_DEBUNK_IDS": [],
    "REASON": "<reason>",
    "CONFIDENCE": 0.95
})
```
 
Post text: {post_text}
Image description: {image_description}
"""


# ==============================================================================
# 2. RETRIEVERS (BM25 & DENSE OVER CHROMADB)
# ==============================================================================
class BM25Retriever:
    def __init__(self, collection):
        data = collection.get(include=["documents", "metadatas"])
        self.ids = data["ids"]
        self.documents = data["documents"]
        self.metadatas = data["metadatas"]
        tokenized_corpus = [doc.lower().split() for doc in self.documents]
        self.bm25 = BM25Okapi(tokenized_corpus)

    def search(self, query: str, top_n: int = 5) -> list[dict[str, Any]]:
        tokenized_query = query.lower().split()
        scores = self.bm25.get_scores(tokenized_query)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_n]
        return [
            {
                "id": self.ids[i],
                "debunk": self.documents[i],
                "metadata": self.metadatas[i],
                "similarity_score": float(scores[i]),
            }
            for i in top_indices
        ]


class DenseRetriever:
    def __init__(self, collection, model_name: str = DEFAULT_DENSE_MODEL):
        self.collection = collection
        self.embed_model = SentenceTransformer(model_name)

    def search(self, query: str, top_n: int = 5) -> list[dict[str, Any]]:
        query_embedding = self.embed_model.encode(query).tolist()
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_n,
            include=["documents", "distances"],
        )
        candidates = []
        for doc, doc_id, distance in zip(
            results["documents"][0], results["ids"][0], results["distances"][0]
        ):
            candidates.append(
                {
                    "debunk": doc,
                    "id": doc_id,
                    "similarity_score": float(distance),
                }
            )
        return candidates


# ==============================================================================
# 3. DATABASE SEARCH TOOL (WITH CLEAN ORACLE HOOK)
# ==============================================================================
@tool
def search_debunk_db(query: str) -> list:
    """
    Searches the local database of previously fact-checked social media posts
    and returns the most similar known claims with their debunks, as a list of
    up to 5 dicts each containing debunk, id, and similarity_score.

    Args:
        query: A short, specific description of the core factual claim
    """
    if ACTIVE_RETRIEVER is None:
        raise RuntimeError("ACTIVE_RETRIEVER is not initialized.")

    candidates = ACTIVE_RETRIEVER.search(query, top_n=5)

    if ORACLE_GOLD and ORACLE_GOLD.get("id") is not None:
        gold_id = ORACLE_GOLD["id"]
        if not any(r["id"] == gold_id for r in candidates):
            gold_entry = {
                "id": gold_id,
                "debunk": ORACLE_GOLD["text"],
                "similarity_score": 0.0,
            }
            candidates = candidates[:-1] + [gold_entry] if candidates else [gold_entry]
            ORACLE_RNG.shuffle(candidates)

    return candidates


def extract_post_fields(post_obj: dict[str, Any]) -> tuple[str, str]:
    post_text = post_obj.get("post_text") or ""
    description = post_obj.get("image_description") or ""
    if post_obj.get("image_ocr"):
        description = (description + " " + post_obj["image_ocr"]).strip()
    return post_text, description


def build_ground_truth_map(collection, posts_by_id: dict[str, Any]) -> dict[int, dict[str, Any]]:
    stored = collection.get(include=["documents"])
    text_to_debunk_ids = defaultdict(list)
    for debunk_id, doc_text in zip(stored["ids"], stored["documents"]):
        text_to_debunk_ids[doc_text].append(debunk_id)

    post_to_debunk = {}
    for post_id, post_data in posts_by_id.items():
        pid = int(post_id)
        text = post_data.get("debunk_text")
        post_to_debunk[pid] = {"id": None, "text": text}
        if text is not None:
            for debunk_id in text_to_debunk_ids.get(text, []):
                post_to_debunk[pid]["id"] = debunk_id
    return post_to_debunk


def parse_json_dict(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected dict, got {type(parsed).__name__}")
    return parsed


def run_zero_shot_baseline(
    openai_client: OpenAI, model_id: str, post_text: str, image_description: str, temperature: float = 0.2,
) -> dict[str, Any]:
    user_prompt = f"Post text: {post_text}\nImage description: {image_description}"
    raw_output = ""
    try:
        response = openai_client.chat.completions.create(
            model=model_id,
            messages=[
                {"role": "system", "content": ZERO_SHOT_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        raw_output = response.choices[0].message.content
        prediction = parse_json_dict(raw_output)
        match = bool(prediction.get("MATCH", False))
        db_query = str(prediction.get("DB_QUERY"))
        reason = str(prediction.get("REASON", ""))
        parse_ok = True
    except Exception as e:
        match = False
        db_query = f"{post_text}\n{image_description}".strip()
        reason = f"PARSE_OR_API_ERROR: {type(e).__name__}: {e}"
        parse_ok = False

    if not parse_ok:
        print(f"Warning: Failed to parse model output. Using fallback query. Error: {reason}")
        print(f"Raw output:\n{raw_output}\n")

    candidates = search_debunk_db(db_query)
    ranked_debunk_ids = [item["id"] for item in candidates[:5]]

    return {
        "RAW_OUTPUT": raw_output,
        "MATCH": match,
        "DB_QUERY": db_query,
        "DEBUNK_ID": ranked_debunk_ids[0] if (match and ranked_debunk_ids) else None,
        "RANKED_DEBUNK_IDS": ranked_debunk_ids,
        "REASON": reason,
        "PARSE_OK": parse_ok,
        "CANDIDATES": candidates,
    }


def build_agent(model_id: str, temperature: float = 0.2) -> CodeAgent:
    model = OpenAIModel(
        model_id=model_id,
        api_base=INFRA_BASE_URL,
        api_key=INFRA_API_KEY,
        temperature=temperature
    )
    return CodeAgent(tools=[search_debunk_db], model=model, max_steps=10)


def full_retrieval_report(
    query_data: dict[str, Any],
    post_to_debunk: dict[int, dict[str, Any]],
    retrieval_results: dict[int, list[dict[str, Any]]],
    k: int = 5,
    label: str = "Evaluation",
) -> pd.DataFrame:
    records = []
    for idx, candidates in retrieval_results.items():
        true_id = post_to_debunk[idx]["id"]
        group_id = query_data[str(idx)].get("final_group", "unknown")
        ranked_ids = [c["id"] for c in candidates[:k]]
        scores = [float(c.get("similarity_score", 0.0)) for c in candidates[:k]]

        top_score = scores[0] if scores else 0.0
        margin = (scores[0] - scores[1]) if len(scores) > 1 else top_score

        if true_id is not None:
            has_debunk = True
            if true_id in ranked_ids:
                rank = ranked_ids.index(true_id) + 1
                rr = 1.0 / rank
                ndcg = 1.0 / np.log2(rank + 1)
                hit_1 = int(rank == 1)
                hit_k = 1
            else:
                rank, rr, ndcg, hit_1, hit_k = np.nan, 0.0, 0.0, 0, 0
        else:
            has_debunk = False
            rank, rr, ndcg, hit_1, hit_k = np.nan, np.nan, np.nan, np.nan, np.nan

        records.append(
            {
                "group": group_id,
                "has_debunk": has_debunk,
                "hit_1": hit_1,
                f"hit_{k}": hit_k,
                "rr": rr,
                "ndcg": ndcg,
                "rank": rank,
                "top_score": top_score,
                "score_margin": margin,
                "top1_is_correct": int(has_debunk and hit_1 == 1),
            }
        )

    res = pd.DataFrame(records)
    pos = res[res["has_debunk"]]
    grp = pos.groupby("group")[["hit_1", f"hit_{k}", "rr", "ndcg"]].mean()

    summary = {
        "Recall@1 (Micro)": f"{pos['hit_1'].mean():.4f}",
        f"Recall@{k} (Micro)": f"{pos[f'hit_{k}'].mean():.4f}",
        f"MRR@{k} (Micro)": f"{pos['rr'].mean():.4f}",
        f"nDCG@{k} (Micro)": f"{pos['ndcg'].mean():.4f}",
        "Recall@1 (Macro-Group)": f"{grp['hit_1'].mean():.4f}",
        f"MRR@{k} (Macro-Group)": f"{grp['rr'].mean():.4f}",
        "Top-1 PR-AUC (Score Separation)": f"{average_precision_score(res['top1_is_correct'], res['top_score']):.4f}",
        "Top-1 ROC-AUC (Score Separation)": f"{roc_auc_score(res['top1_is_correct'], res['top_score']):.4f}",
        "Median Rank (When Found)": f"{pos['rank'].median():.1f}",
    }
    return pd.Series(summary, name=label).to_frame()


# ==============================================================================
# 5. SINGLE-MODEL EVALUATION RUNNER
# ==============================================================================
def evaluate_single_run(
    args: argparse.Namespace,
    model_id: str | None,
    query_data: dict[str, Any],
    post_to_debunk: dict[int, dict[str, Any]],
    openai_client: OpenAI | None,
    output_path: Path,
    run_idx: int,
) -> pd.DataFrame:
    global ORACLE_GOLD

    agent = build_agent(args.model_id) if args.mode == "agent" else None
    total = len(query_data) 
    output_path.parent.mkdir(parents=True, exist_ok=True)


    run_label = f"{args.mode} | {args.retriever} | model={args.model_id or 'none'} | oracle={args.true_debunk}"
    print(f"\n>>> Starting run: {run_label}")
    print(f">>> Saving outputs to: {output_path}")

    #chceck for existing output file and load completed indices to resume
    completed_indices: set[int] = set()
    if output_path.exists():
        with open(output_path, "r", encoding="utf-8") as in_f:
            for line in in_f:
                line = line.strip()
                rec = json.loads(line)
                completed_indices.add(int(rec["index"]))
        print(f">>> Resuming {output_path.name}: {len(completed_indices)}/{total} already done.")
    
    with open(output_path, "a", encoding="utf-8") as out_f:
        for index in range(total):
            if index in completed_indices:
                continue
            current_post = query_data[str(index)]
            post_text, description = extract_post_fields(current_post)
            gold_entry = post_to_debunk[index]

            ORACLE_GOLD = gold_entry if args.true_debunk else None

            if args.mode == "retrieval-only":
                query = f"{post_text}\n{description}".strip()
                candidates = search_debunk_db(query)
                #retrieval_for_report[index] = candidates
                pred = {
                    "DEBUNK_ID": candidates[0]["id"] if candidates else None,
                    "RANKED_DEBUNK_IDS": [c["id"] for c in candidates],
                }

            elif args.mode == "zero-shot":
                pred = run_zero_shot_baseline(openai_client, model_id, post_text, description)

            else:  # args.mode == "agent"
                task = (
                    TASK_TEMPLATE
                    .replace("{post_text}", str(post_text))
                    .replace("{image_description}", str(description))
                )
                raw_out = agent.run(task)
                pred = raw_out if isinstance(raw_out, dict) else {"RAW_OUTPUT": str(raw_out)}
                
            record = {
                "index": index,
                "model_id": args.model_id,
                "true_debunk_id": gold_entry["id"],
                "prediction": pred,
            }
            out_f.write(json.dumps(record, ensure_ascii=False) + "\n")
            out_f.flush()

            if index % 500 == 0 or index == total - 1:
                print(f"run {run_idx} [{args.model_id or 'retrieval'} | {index + 1}/{total}] Done (true={gold_entry['id']}, pred={pred.get('DEBUNK_ID')})")

    ORACLE_GOLD = None



# ==============================================================================
# 6. MAIN CLI RUNNER (LOOPS ACROSS MODELS)
# ==============================================================================
def main():
    global ACTIVE_RETRIEVER

    parser = argparse.ArgumentParser(description="Fact-checking retrieval & classification evaluation across models")
    parser.add_argument("--mode", choices=["retrieval-only", "zero-shot", "agent"],default="zero-shot",help="Execution mode: pure retrieval, 0-shot LLM baseline, or CodeAgent",)
    parser.add_argument("--retriever", choices=["bm25", "dense"], default="dense", help="Database retrieval backend",)
    parser.add_argument("--true-debunk",action="store_true",help="Oracle mode: guarantee ground-truth debunk appears in top-5 DB results",)
    parser.add_argument("--models",nargs="+",default=DEFAULT_MODELS,help="List of models to loop through (e.g. --models qwen kimi glm or full e-INFRA model IDs)",)

    parser.add_argument("--model_id", type=str, default='glm-5.3-flash', help="Specific model ID to evaluate[kimi-k3, qwen3.8-27b, glm-5.3-flash]")
    parser.add_argument("--runs", type=int, default=3, help="Number of repeated runs per model")
    parser.add_argument("--dense-model", default=DEFAULT_DENSE_MODEL, help="SentenceTransformer model for dense retrieval")
    parser.add_argument("--data-path", default="../../../analyzed_grouped.json", help="Path to analyzed_grouped.json")
    parser.add_argument("--chroma-path", default="../../chroma_db", help="Path to ChromaDB directory")
    parser.add_argument("--collection", default="debunks", help="ChromaDB collection name")
    parser.add_argument("--output-dir", default="results", help="Directory to save per-model JSONL files and summary CSV")

    args = parser.parse_args()

    with open(args.data_path, "r", encoding="utf-8") as f:
        query_data = json.load(f)

    chroma_client = chromadb.PersistentClient(path=args.chroma_path)
    collection = chroma_client.get_collection(name=args.collection)
    post_to_debunk = build_ground_truth_map(collection, query_data)

    print(f"Initializing {args.retriever.upper()} retriever...")
    if args.retriever == "bm25":
        ACTIVE_RETRIEVER = BM25Retriever(collection)
    else:
        ACTIVE_RETRIEVER = DenseRetriever(collection, model_name=args.dense_model)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    oracle_tag = "oracle" if args.true_debunk else "standard"

    # Retrieval-only does not depend on any LLM model
    if args.mode == "retrieval-only":
        out_path = out_dir / f"retrieval_only_{args.retriever}_{oracle_tag}.jsonl"
        evaluate_single_run(args, None, query_data, post_to_debunk, None, out_path)
        return

    openai_client = OpenAI(api_key=INFRA_API_KEY, base_url=INFRA_BASE_URL)

    for run_idx in range(args.runs):
        out_path = out_dir / f"{args.mode}_{args.retriever}_{args.model_id}_{oracle_tag}_run{run_idx}.jsonl"
        evaluate_single_run(
            args=args,
            model_id=args.model_id,
            run_idx=run_idx,
            query_data=query_data,
            post_to_debunk=post_to_debunk,
            openai_client=openai_client if args.mode == "zero-shot" else None,
            output_path=out_path,
        )


if __name__ == "__main__":
    main()