# e-infra API token
INFRA_API_KEY = 'sk-e9ab998f04c3407ab0f5a7dda0b84cfd'
INFRA_BASE_URL = "https://llm.ai.e-infra.cz/v1/"          
MODEL_ID = "kimi-k3"

from smolagents import OpenAIModel, CodeAgent, ActionStep, tool
import json
import chromadb
from sentence_transformers import SentenceTransformer
import openai
openai.api_key = INFRA_API_KEY
openai.base_url = INFRA_BASE_URL  

from io import BytesIO
from time import sleep

import helium
import os
from dotenv import load_dotenv
from PIL import Image
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys


# Load environment variables
load_dotenv()

def _json_fallback(obj):
    if isinstance(obj, bytes):
        return f"<omitted {len(obj)} bytes>"
    return str(obj)

def save_data(data, file='data'):
    filepath = file + ".json"
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False, default=_json_fallback)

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
    up to 5 dicts each containing matched_claim_text, debunk_text.

    Args:
        query: A short, specific description of the core factual claim
    """
    query_embedding = embed_model.encode(query).tolist()
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=5,
    )
    candidates = []
    for doc, id in zip(
        results["documents"][0], results['ids'][0]
    ):
        candidates.append(
            {
                "debunk": doc,
                "id": id
                
            }
        )
    return candidates

@tool
def search_item_ctrl_f(text: str, nth_result: int = 1) -> str:
    """
    Searches for text on the current page via Ctrl + F and jumps to the nth occurrence.
    Args:
        text: The text to search for
        nth_result: Which occurrence to jump to (default: 1)
    """
    elements = driver.find_elements(By.XPATH, f"//*[contains(text(), '{text}')]")
    if nth_result > len(elements):
        raise Exception(f"Match n°{nth_result} not found (only {len(elements)} matches found)")
    result = f"Found {len(elements)} matches for '{text}'."
    elem = elements[nth_result - 1]
    driver.execute_script("arguments[0].scrollIntoView(true);", elem)
    result += f"Focused on element {nth_result} of {len(elements)}"
    return result

@tool
def go_back() -> None:
    """Goes back to previous page."""
    driver.back()

@tool
def close_popups() -> str:
    """
    Closes any visible modal or pop-up on the page. Use this to dismiss pop-up windows!
    This does not work on cookie consent banners.
    """
    webdriver.ActionChains(driver).send_keys(Keys.ESCAPE).perform()


# 1. Configure Chrome options (omit --user-data-dir so Selenium manages a clean temp profile)
chrome_options = webdriver.ChromeOptions()
#chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")
chrome_options.add_argument("--force-device-scale-factor=1")
chrome_options.add_argument("--window-size=1000,1350")
chrome_options.add_argument("--disable-pdf-viewer")
chrome_options.add_argument("--disable-blink-features=AutomationControlled")
chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
chrome_options.add_experimental_option("useAutomationExtension", False)

# 2. Launch signed ChromeDriver
driver = webdriver.Chrome(options=chrome_options)

# 3. Strip "HeadlessChrome" from the actual installed browser's User-Agent & mask webdriver
real_ua = driver.execute_script("return navigator.userAgent").replace("HeadlessChrome", "Chrome")
driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": real_ua})
driver.execute_cdp_cmd(
    "Page.addScriptToEvaluateOnNewDocument",
    {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"},
)

# 4. Attach to Helium
helium.set_driver(driver)


# Set up screenshot callback
def save_screenshot(memory_step: ActionStep, agent: CodeAgent) -> None:
    sleep(1.0)  # Let JavaScript animations happen before taking the screenshot
    driver = helium.get_driver()
    current_step = memory_step.step_number
    if driver is not None:
        for previous_memory_step in agent.memory.steps:  # Remove previous screenshots for lean processing
            if isinstance(previous_memory_step, ActionStep) and previous_memory_step.step_number <= current_step - 2:
                previous_memory_step.observations_images = None
        png_bytes = driver.get_screenshot_as_png()
        image = Image.open(BytesIO(png_bytes))
        print(f"Captured a browser screenshot: {image.size} pixels")
        memory_step.observations_images = [image.copy()]  # Create a copy to ensure it persists

    # Update observations with current URL
    url_info = f"Current url: {driver.current_url}"
    memory_step.observations = (
        url_info if memory_step.observations is None else memory_step.observations + "\n" + url_info
    )

def build_agent():
    # Now let's create our web automation agent:
    model = OpenAIModel(
                model_id = MODEL_ID,
                api_base=INFRA_BASE_URL,
                api_key=INFRA_API_KEY,
            )

    # Create the agent
    agent = CodeAgent(
        tools=[go_back, close_popups, search_item_ctrl_f, search_debunk_db],
        model=model,
        additional_authorized_imports=["helium"],
        step_callbacks=[save_screenshot],
        max_steps=30,
        verbosity_level=2,
    )

    # Import helium for the agent
    agent.python_executor("from helium import *")
    return agent 


helium_instructions = """
You can use helium to access websites. Don't bother about the helium driver, it's already managed.
We've already ran "from helium import *"
Then you can go to pages!
Code:
go_to('github.com/trending')
```<end_code>

You can directly click clickable elements by inputting the text that appears on them.
Code:
click("Top products")
```<end_code>

If it's a link:
Code:
click(Link("Top products"))
```<end_code>

If you try to interact with an element and it's not found, you'll get a LookupError.
In general stop your action after each button click to see what happens on your screenshot.
Never try to login in a page.

To scroll up or down, use scroll_down or scroll_up with as an argument the number of pixels to scroll from.
Code:
scroll_down(num_pixels=1200) # This will scroll one viewport down
```<end_code>

When you have pop-ups with a cross icon to close, don't try to click the close icon by finding its element or targeting an 'X' element (this most often fails).
Just use your built-in tool `close_popups` to close them:
Code:
close_popups()
```<end_code>

You can use .exists() to check for the existence of an element. For example:
Code:
if Text('Accept cookies?').exists():
    click('I accept')
```<end_code>
"""

TASK_TEMPLATE = """You are a fact-checking narrative retrieval agent. Your goal is to match a social media post against a local database of previously fact-checked claims (`search_debunk_db`) and return an ordered list of the top 5 most relevant candidate debunk IDs, ranked from most relevant (rank 1) to least relevant (rank 5).

Available Tools & Browser Functions:
1. `search_debunk_db(query: str) -> list[dict]`: Searches the local database of debunked claims. Returns up to 5 dicts with keys `id` and `debunk`.
2. `close_popups() -> str`: Dismisses visible modal overlays or pop-up windows by pressing Escape (does NOT close cookie consent banners).
3. `search_item_ctrl_f(text: str, nth_result: int = 1) -> str`: Finds and scrolls to specific text on the current webpage.
4. `go_back() -> None`: Navigates back to the previous webpage.
5. Helium functions (`go_to(url)`, `write(text)`, `press(ENTER)`, `click(text)`, `scroll_down(num_pixels)`, `Text(text).exists()`): Use these to search the web in the browser, open pages, dismiss cookie banners, and read articles.

Cascading Retrieval Policy (Follow in Order):
1. **Extract the Core Claim:** Strip away sarcasm, hashtags, emojis, and emotional framing to identify the underlying factual claim.
2. **Search Local DB First:** Always start by querying `search_debunk_db` with a clear, literal statement of the claim.
3. **Evaluate Local Candidates:** Check if any retrieved `debunk` addresses the exact same underlying claim (not merely the same general topic). 
   - If you find a genuine match immediately, proceed straight to Step 6.
   - If no candidate matches, try **one** reformulated query on `search_debunk_db` using alternative phrasing or synonyms (never repeat the exact same query).
4. **Web Search & Page Inspection Fallback (Only if DB Retrieval Fails):**
   - If `search_debunk_db` still fails to return a genuine match, use web search to find background context on the underlying event or rumor.
   - **Handling Pop-ups & Cookie Banners:** If a cookie consent banner, newsletter modal, paywall overlay, or pop-up blocks the page in your browser view, dismiss it before reading or scrolling:
     * Call `close_popups()`, **or** call `click(...)` on the visible dismiss/consent button text (e.g., `click("Reject all")`, `click("Accept all")`, `click("Accept")`, `click("Close")`, `click("No thanks")`, or `click("X")`).
     * Never spend more than 2 attempts trying to close a stubborn pop-up—if a site remains blocked, go back and open a different URL.
5. **Re-Query Local DB with Web Context:** Using the factual details discovered from the web, formulate a clearer, canonical claim query and search `search_debunk_db` again to see if a matching debunk now surfaces.
6. **Strict ID Integrity & Final Output:** Every ID in `RANKED_DEBUNK_IDS` MUST be copied character-for-character from an `id` field returned by `search_debunk_db` during your run. Never invent IDs or use URLs from `web_search`. Return a valid Python dictionary via `final_answer(...)`.
7. **RANKED_DEBUNK_IDS: ** You must always return top 5 debunk_ids, no matter if the match was found. 

You must ALWAYS respond by writing Python code in a fenced code block, and finish by calling
final_answer(...) with your result -- never answer in plain text outside a code block.

Your final answer must be a Python dictionary with the following structure:
```py
# ILLUSTRATIVE EXAMPLE ONLY — DO NOT COPY THESE DUMMY VALUES
final_answer({
    "MATCH": True,  # bool: True or False
    "USED_WEB_SEARCH": True,  # bool: True or False
    "DEBUNK_ID": "debunk_104",  # str or None: top matching ID from search_debunk_db (None if no match)
    "RANKED_DEBUNK_IDS": ["debunk_104", "debunk_219", "debunk_305", "debunk_412", "debunk_501"],  # list[str]: 5 IDs from search_debunk_db
    "CONFIDENCE": 0.95,  # float: score between 0.0 and 1.0
    "REASON": "debunk_104 directly refutes the claim about boiled garlic water curing COVID-19.",  # str: brief justification based on retrieved evidence
    "RELEVANT_WEB_LINKS": [  # list[dict]: empty list [] if web_search was not used
        {"url": "https://www.snopes.com/fact-check/garlic-water-cures-covid/", "description": "Snopes article debunking the claim that boiled garlic water cures COVID-19."},  # description should explain how the web info was used in retrieval
        {"url": "https://www.cdc.gov/coronavirus/2019-ncov/prevent-getting-sick/prevention.html", "description": "CDC guidelines on preventing COVID-19, which do not mention garlic water as a cure."}
    ]
})
```

Post text: {post_text}
Image description : {image_description}
"""


# def get_total_cost(agent):
#     """Sum the per-call cost OpenRouter reports across every step of this run."""
#     total_cost = 0.0
#     per_step = []
#     for step in agent.memory.steps:
#         msg = getattr(step, "model_output_message", None)
#         if msg is None or msg.raw is None:
#             continue
#         usage = getattr(msg.raw, "usage", None)
#         if usage is None:
#             continue
#         usage_dict = usage.model_dump() if hasattr(usage, "model_dump") else dict(usage)
#         cost = usage_dict.get("cost", 0.0) or 0.0
#         total_cost += cost
#         per_step.append(cost)
#     return total_cost, per_step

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

def get_result_dict(raw_answer, steps, errors):
    result = dict()
    result['raw_answer'] = raw_answer
    result['steps'] = steps
    result['num_steps'] = len(steps)
    result['errors'] = errors
    #result['parsed_answer'] = parsed_answer
    return result

for run_id in range(3):
    results_file = f'results/task_2_web_search/results_{MODEL_ID}_run{run_id}'
    traj_file = f'results/task_2_web_search/trajectories_{MODEL_ID}_run{run_id}'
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
        task = (
            TASK_TEMPLATE
            .replace("{post_text}", str(post_text))
            .replace("{image_description}", str(description))
        )

        result = agent.run(task)

        # extract results 
        steps = get_step_contents(agent)
        errors = get_errors(agent)
        current_results = get_result_dict(result, steps, errors)

        # save current results 
        results[index] = current_results
        save_data(results, results_file)

        # save full steps trajectory separately
        full_steps = agent.memory.get_succinct_steps()
        try:
            traj_data = load_data(traj_file)
        except Exception:
            traj_data = {}
        traj_data[index] = full_steps
        save_data(traj_data, traj_file)


