import base64
from openai import OpenAI
# in this script we try more models and pick best 2 (visually) for images description
open_reuters_api_key = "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"
open_ai_api_key = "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"

client = OpenAI(
  base_url="https://openrouter.ai/api/v1",
  api_key=open_reuters_api_key,
)
prompt = ''' Analyze the image and extract information in a structured way.

Tasks:
1) If the image contains readable text, extract all visible text.
2) If the image contains visual content (objects, people, scene), describe it briefly.

Rules:
- If both text and image content are present, include BOTH.
- Keep the description concise (1–2 sentences).
- Do not hallucinate unclear text.

Return strictly in JSON format:
{
  "text": "extracted text or empty string",
  "description": "image description or empty string"
}
'''

# encode image to appropriate format for llm
def encode_image(path):
    with open(path, "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode("utf-8")
    return image_base64

# define different models from gpt and qwen family
gpt_41_mini = "openai/gpt-4.1-mini"
gpt_41 = "openai/gpt-4.1"
gpt_55 = "openai/gpt-5.5"
gpt_54 = "openai/gpt-5.4"
gpt_52 = "openai/gpt-5.2"
gpt_54_mini = "openai/gpt-5.4-mini"

qwen_3_vl_235b = "qwen/qwen3-vl-235b-a22b-instruct"
qwen_3_vl_32b = "qwen/qwen3-vl-32b-instruct"
qwen_25_vl_7b = "qwen/qwen2.5-vl-72b-instruct"
qwen_25_vl_3b = "qwen/qwen2.5-vl-32b-instruct"

test_images = ["images/post_13_img.jpg", "images/post_367_img.jpg", "images/post_539_img.jpg"]
# biggest image = ["images/post_409_img.jpg"]

# iterate through images and inspect output - completion
for image in ["images/post_409_img.jpg"]:
    print(image)
    completion = client.chat.completions.create(
    extra_body={},
    model=gpt_52,
    messages=[
        {
        "role": "user",
        "content": [
            {
            "type": "text",
            "text": prompt
            },
            {
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{encode_image(image)}"
            }
            }
        ]
        }
    ],
    max_tokens = 600,
    )
    print(completion)
    print(completion.choices[0].message.content)
    print(completion.usage)