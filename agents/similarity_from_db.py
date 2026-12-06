import ast
import glob
import json
import re
from typing import Any
import argparse

import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer

# ==============================================================================
# CONFIGURATION
# ==============================================================================
TRAJECTORY_GLOB = "results/task_2_web_search/trajectories_glm-5.3-flash_run1.json"
OUTPUT_PATH = "results/task_2_web_search/query_similarity_glm-5.3-flash_run1.json"
RUN = 1

CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "debunks"
DENSE_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
TOP_N = 5


# ==============================================================================
# 1. EXTRACT QUERIES FROM PYTHON CODE_ACTION (AST + REGEX FALLBACK)
# ==============================================================================
def extract_queries_from_code(code_action: str | None) -> list[str]:
    if not code_action or "search_debunk_db" not in code_action:
        return []

    queries: list[str] = []
    try:
        tree = ast.parse(code_action)
        var_map: dict[str, str] = {}

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        var_map[target.id] = node.value.value

            elif isinstance(node, ast.Call):
                func_name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if func_name == "search_debunk_db":
                    arg_node = node.args[0] if node.args else next(
                        (kw.value for kw in node.keywords if kw.arg == "query"), None
                    )
                    if isinstance(arg_node, ast.Constant) and isinstance(arg_node.value, str):
                        queries.append(arg_node.value)
                    elif isinstance(arg_node, ast.Name) and arg_node.id in var_map:
                        queries.append(var_map[arg_node.id])
    except SyntaxError:
        pass

    if not queries:
        for m in re.finditer(r'search_debunk_db\(\s*(?:query\s*=\s*)?(["\'])(.*?)\1', code_action, re.DOTALL):
            queries.append(m.group(2))

    return queries


# ==============================================================================
# 2. DIRECT DENSE RETRIEVER (CHROMADB + SENTENCETRANSFORMER)
# ==============================================================================
class DirectDenseRetriever:
    def __init__(self, chroma_path: str, collection_name: str, model_name: str):
        client = chromadb.PersistentClient(path=chroma_path)
        self.collection = client.get_collection(name=collection_name)
        self.embed_model = SentenceTransformer(model_name)

    def search(self, query: str, top_n: int = 5) -> list[dict[str, Any]]:
        q_emb = self.embed_model.encode(query).tolist()
        res = self.collection.query(
            query_embeddings=[q_emb],
            n_results=top_n,
            include=["documents", "distances"],
        )
        return [
            {
                "id": doc_id,
                "debunk": doc_text,
                "similarity_score": float(dist),
            }
            for doc_id, doc_text, dist in zip(
                res["ids"][0], res["documents"][0], res["distances"][0]
            )
        ]


# ==============================================================================
# 3. BUILD DATAFRAME BY EXTRACTING QUERIES & RE-QUERYING CHROMADB
# ==============================================================================
def build_trajectories_df(
    trajectories: dict[str, Any],
    retriever: DirectDenseRetriever,
    top_n: int = 5,
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    query_cache: dict[str, list[dict[str, Any]]] = {}

    for post_id, steps_list in trajectories.items():
        for step in steps_list[1:]:
            step_num = step.get("step_number")
            queries = extract_queries_from_code(step.get("code_action"))

            for _, query in enumerate(queries):
                if query not in query_cache:
                    query_cache[query] = retriever.search(query, top_n=top_n)

                results = query_cache[query]
                scores = [r["similarity_score"] for r in results]

                records.append(
                    {
                        "run": args.run,
                        "post_id": int(post_id),
                        "step_number": step_num,
                        "query": query,
                        "avg_similarity": (sum(scores) / len(scores)),
                        "top1_similarity": scores[0] if scores else None,
                        "search_results": results,
                        "len_search_results": len(results),
                        "ids_search_results": [r["id"] for r in results],
                    }
                )

    return records

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract agent search queries from trajectory logs and compute dense retrieval similarities."
    )
    parser.add_argument(
        "--input",
        type=str,
        default="results/task_2_web_search/trajectories_glm-5.3-flash_run1.json",
        help="Input trajectory JSON path or glob pattern.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="results/task_2_web_search/query_similarity_glm-5.3-flash_run1.json",
        help="Output JSON file path.",
    )
    parser.add_argument(
        "--run",
        type=int,
        default=1,
        help="Run number to tag in the extracted records.",
    )
    return parser.parse_args()

# ==============================================================================
# MAIN
# ==============================================================================
if __name__ == "__main__":
    args = parse_args()

    file_path = sorted(glob.glob(args.input))[0]
    print(f"Found trajectory file: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        trajectories = json.load(f)

    retriever = DirectDenseRetriever(CHROMA_PATH, COLLECTION_NAME, DENSE_MODEL)
    res = build_trajectories_df(trajectories, retriever=retriever, top_n=TOP_N)
    traj_df = pd.DataFrame(res)

    print(traj_df[["run", "post_id", "step_number", "query", "avg_similarity", "ids_search_results"]].head(15))
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(res)} records to {args.output}")