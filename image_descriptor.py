import json
import matplotlib.pyplot as plt

from PIL import Image
import imagehash
import base64
from openai import OpenAI

def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

def get_hash(path):
    # hash the image
    img = Image.open(path).convert("RGB")
    return imagehash.phash(img)

def is_duplicate(hash1, hash2, threshold=5):
    return abs(hash1 - hash2) <= threshold

def show_duplicated_images(groups):
    for representant, paths in groups.items():
        if len(paths) > 1:
            print(paths)
            fig, axes = plt.subplots(1, len(paths), figsize=(15, 5))
            for i, path in enumerate(paths):
                img = Image.open('../images/' + path)
                axes[i].imshow(img)
                axes[i].axis("off")
            plt.show()

# Load image in appropriate format for LLM
def encode_image(path):
    with open(path, "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode("utf-8")
    return image_base64

def describe_image(image):
    # describe images using gpt5.4 and qwen
    #open_reuters_api_key = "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"
    open_reuters_api_key = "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"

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
    description = []
    models = ["qwen/qwen3-vl-32b-instruct", "openai/gpt-5.4"]
    for model in models:
        print(model)
        completion = client.chat.completions.create(
        extra_body={},
        model= model,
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
        max_tokens = 4000,
        )
        description.append((model, completion.choices[0].message.content))

        # log the ouptut of the model also in log file
        with open('image_description/log_file.txt', 'a', encoding="utf-8") as f:
            print(100 * '-', file=f)
            print(image,file=f)
            print(model, file=f)
            print(completion, file = f)
            print(completion.choices[0].message.content, file = f)
            print(completion.usage, file = f)

    return description

# create groups of identical images using the image hash
hashes = {}
groups= {}

for file in os.listdir('images'):
    path = 'images/'+file
    h = get_hash(path)

    found = False
    for existing_path, existing_hash in hashes.items():
        if abs(h - existing_hash) <= 5:
            groups[existing_path].add(file)
            found = True
            break
    if not found:
        hashes[file] = h
        groups[file] = {file}

# unique images for description
images_to_describe = list(groups.keys())

# load the produced descriptions so far
image_descriptions = load_data('image_description/qwen_gpt_images_descriptions')
processed_images = [int(id) for id in list(image_descriptions.keys())]

# get and store descriptions from LLMs
for i,image in enumerate(images_to_describe):

    post = int(image.split('_')[1])
    if post in processed_images:
        print('skipping ', post )
        continue

    image_descriptions[post] = dict()
    print(i,' processing: ',image, post)
    description = describe_image('images/' + image)

    for identical_image in groups[image]:
        identical_post = identical_image.split('_')[1]
        image_descriptions[identical_post] = dict()
        for model, desc in description:
            image_descriptions[identical_post][model] = desc
    #store_data(image_descriptions, 'image_description/qwen_gpt_images_descriptions')

# sort and store
# image_descriptions = {int(key): value for key, value in image_descriptions.items()}
# sorted_data = dict(sorted(image_descriptions.items()))
#store_data(sorted_data, 'image_description/image_descriptions_sorted')

# produce final descriptions ocr from gpt and description from qwen
processed_data = dict()
for key,value in image_descriptions.items():
    # get individidual outputs from models
    gpt_desc = value["openai/gpt-5.4"]
    qwen_desc = value["qwen/qwen3-vl-32b-instruct"]
    processed_data[key] = dict()
    processed_data[key]['image_ocr'] = json.loads(gpt_desc)['text']

    # for some data qwen ended up with error -> take description from gpt
    try :
        processed_data[key]['image_description'] = json.loads(qwen_desc)['description']
    except:
        processed_data[key]['image_description'] = json.loads(gpt_desc)['description']

#store_data(processed_data, 'image_description/descriptions')

# # appending descriptions from qwen and gpt to final data
# descriptions = load_data('image_description/descriptions')
# whole_data = load_data('data/final_data')
# images = list(descriptions.keys())
#
# for key in whole_data.keys():
#     # add id to match the image ids
#     whole_data[key]['ID'] = key
#     whole_data[key].pop('ocr')
#
#     # do some useful processing of the data
#     if whole_data[key]['post_text'] == "post link not processed":
#         whole_data[key]['post_text'] = None
#
#     # add descriptions to the whole data
#     if key in images:
#         whole_data[key]["image_ocr"] = descriptions[key]['image_ocr']
#         whole_data[key]["image_description"] = descriptions[key]['image_description']
#     else:
#         whole_data[key]["image_ocr"] = None
#         whole_data[key]["image_description"] = None
#
# # store back processed data
# store_data(whole_data, 'data/final_data')
