# e-infra API token
INFRA_API_KEY = 'sk-e9ab998f04c3407ab0f5a7dda0b84cfd'
INFRA_BASE_URL = "https://llm.ai.e-infra.cz/v1/"          
MODEL_ID = "glm-5.3"
#MODEL_ID = "kimi-k3"

import os
from io import BytesIO
from time import sleep
from smolagents import OpenAIModel
import re 

from smolagents import CodeAgent, tool
from smolagents.agents import ActionStep
import pandas as pd
import json
import chromadb
from sentence_transformers import SentenceTransformer
from smolagents import CodeAgent, TransformersModel, tool

import openai
openai.api_key = INFRA_API_KEY
openai.base_url = INFRA_BASE_URL

# functions for saving and loading the data
def save_data(data, file='data'):
    filepath = file + ".json"
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_data(file='data'):
    filepath = file + ".json"
    if not os.path.exists(filepath):
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=4, ensure_ascii=False)
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

# load the data
data = list(load_data('../analyzed_grouped').values())

DENSE_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "debunks"
SMOLLM_MODEL_ID = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
MAX_STEPS = 10

embed_model = SentenceTransformer(DENSE_MODEL_NAME)
chroma_client = chromadb.PersistentClient(path=CHROMA_PATH) 
collection = chroma_client.get_collection(COLLECTION_NAME)

@tool
def search_debunk_db(query: str) -> list:
    """
    Searches the local database of previously fact-checked social media posts
    and returns the most similar known claims with their debunks, as a list of
    up to 5 dicts each containing debunk, id, and distance.

    Args:
        query: A short, specific description of the core factual claim
    """
    query_embedding = embed_model.encode(query).tolist()
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=5,
        include=["documents", "distances"]
    )
    candidates = []
    for doc, id, distance in zip(
        results["documents"][0], results['ids'][0], results['distances'][0]
    ):
        candidates.append(
            {
                "debunk": doc,
                "id": id,
                "similarity_score": float(distance)
            }
        )
    return candidates

TASK_TEMPLATE = """You match new social media posts against a database of posts that have \
already been fact-checked, to find out if a post repeats a known false or misleading claim.
 
Policy:
- First, mentally extract the core factual claim from the post below (ignore sarcasm, \
hashtags, emotional tone, emojis).
- Use the search_debunk_db tool to search for it.
- Judge each candidate according to its debunk_text on whether it addresses the SAME \
underlying claim as the input post -- not just whether it's topically related.
- If no candidate is a genuine match, reformulate your query (different phrasing, a more \
literal statement of the claim) and search again. Never use the same query twice.
- Never invent or paraphrase a debunk that didn't come from a tool result.
- CRITICAL: never call final_answer() in the same code block as search_debunk_db(). You \
cannot see the search results until your NEXT step -- so if you call final_answer() in the \
same block as the search, you are answering blind, before you've seen what the search \
actually found. Always call search_debunk_db() ALONE, wait to see its printed output on \
your next turn, and only THEN decide whether to search again or call final_answer().
- The debunk_id you report MUST be copied exactly, character-for-character, from a \
debunk_id field in a search_debunk_db result you actually received. Never invent, guess, \
shorten, or modify a debunk_id.
- If nothing genuinely matches after your searches, say so explicitly and give no debunk_id.
- Verdict is True or False, whether the post is DEZINFORMATION (if u find matching debunk then Verdict should be True)
- Confidence is always the number between 0 and 1, represents how confident you are about the verdict.
- Always return final answer as a valid dictionary with appropriate keys 

 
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
final_answer("MATCH: yes. DEBUNK_ID: <debunk_id from the tool result above>. Verdict: <verdict>. Reason: <reason>. Confidence: <confidence>")
```
 
If nothing matched:
```py
final_answer("MATCH: no. Verdict: <verdict>. Reason: <reason>. Confidence: <confidence>")
```
 
Post text: {post_text}
Image description: {image_description}
"""

def build_agent() -> CodeAgent:

    # model = OpenAIModel(
    #     model_id = "qwen/qwen3-coder",
    #     #model_id="openai/gpt-4o",
    #     api_base="https://openrouter.ai/api/v1",
    #     api_key=OPENROUTER_API_KEY,
    # )
    model = OpenAIModel(
            model_id = MODEL_ID,
            api_base=INFRA_BASE_URL,
            api_key=INFRA_API_KEY,
        )

    return CodeAgent(tools=[search_debunk_db], model=model, max_steps=MAX_STEPS)

def get_total_cost(agent):
    """Sum the per-call cost OpenRouter reports across every step of this run."""
    total_cost = 0.0
    per_step = []
    for step in agent.memory.steps:
        msg = getattr(step, "model_output_message", None)
        if msg is None or msg.raw is None:
            continue
        usage = getattr(msg.raw, "usage", None)
        if usage is None:
            continue
        usage_dict = usage.model_dump() if hasattr(usage, "model_dump") else dict(usage)
        cost = usage_dict.get("cost", 0.0) or 0.0
        total_cost += cost
        per_step.append(cost)
    return total_cost, per_step

def get_step_contents(agent):
    contents = []
    for step in agent.memory.steps:
        if not isinstance(step, ActionStep):
            continue
        msg = getattr(step, "model_output_message", None)
        content = (msg.content if msg is not None else None) or (getattr(step, "model_output", None) or "")
        
        tool_calls = []
        if hasattr(step, "tool_calls") and step.tool_calls:
            for call in step.tool_calls:
                tool_calls.append({
                    "tool_name": getattr(call, "name", None),
                    "arguments": getattr(call, "arguments", None)
                })
                
        observation = getattr(step, "observation", None)

        contents.append({
            "step_number": step.step_number,
            "content": content,
            "tool_calls": tool_calls,
            "observation": observation
        })
    return contents

def get_errors(agent):
    errors = []
    for step_dict in agent.memory.get_full_steps():
        if step_dict.get("error") is not None:
            errors.append({"step_number": step_dict.get("step_number"), "error": step_dict.get("error")})
    return errors

def get_result_dict(raw_answer, cost, steps, errors):
    result = dict()
    result['raw_answer'] = raw_answer
    result['cost'] = cost[0]
    result['steps'] = steps
    result['num_steps'] = len(steps)
    result['errors'] = errors
    #result['parsed_answer'] = parsed_answer
    return result

for run_id in range(3):
    results_file = f'results/results_{MODEL_ID}_run{run_id}'
    results = load_data(results_file)
    processed_data = [int(k) for k in results.keys()]

    # build agent only once 
    agent = build_agent()

    for index in range(len(data)): #range(len(data)):
        if index in processed_data: 
            print(index)
            continue

        if index % 300 == 0: 
            print(f'run:{run_id}, post:{index}')
        current_post = data[index]
        # extract post text and image description from post
        description, post_text = '',''
        if current_post.get('post_text'): 
            post_text += current_post['post_text'] 
        if current_post.get('image_description'): 
            description += current_post['image_description']
        if current_post.get('image_ocr'):
            description += " " + current_post['image_ocr']

        # run the agent for current post 
        task = TASK_TEMPLATE.format(
            post_text=post_text,
            image_description=description  
        )

        result = agent.run(task)

        # extract results 
        steps = get_step_contents(agent)
        cost = get_total_cost(agent)
        errors = get_errors(agent)
        current_results = get_result_dict(result, cost, steps, errors)

        # save current results 
        results[index] = current_results
        save_data(results, results_file)

        # save full steps trajectory separately
        full_steps = agent.memory.get_full_steps()
        try:
            traj_data = load_data(f'results/trajectories_{MODEL_ID}_run{run_id}')
        except Exception:
            traj_data = {}
        traj_data[index] = full_steps
        save_data(traj_data, f'results/trajectories_{MODEL_ID}_run{run_id}')

# meta-centrum password : B3x4css6sjb3x4css6sj 