from paddleocr import PaddleOCR
from PIL import Image
import torch
from transformers import BlipProcessor, BlipForConditionalGeneration
from transformers import LlavaForConditionalGeneration, AutoProcessor
import os
import json
PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = True

def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

images_description = dict()
# OCR
ocr = PaddleOCR(
    use_doc_orientation_classify=False, 
    use_doc_unwarping=False, 
    use_textline_orientation=False,
    text_detection_model_dir=r"C:\.paddlex\official_models\PP-OCRv5_server_det",
    text_recognition_model_dir = r"C:\.paddlex\official_models\PP-OCRv5_server_rec"
    )

data = load_data('data_ocr')
processed_posts = [int(k) for k,v in data.items()]
images =  os.listdir('images')
for img in images: 
    post_id = int(img.replace('post_','').replace('_img.jpg',''))
    if post_id in processed_posts: 
        continue
    
    result = ocr.predict('images/'+ img)
    ocr_text = result[0]['rec_texts']
    ocr_text = ' '.join(ocr_text)
    
    print(post_id, ocr_text)
    images_description[post_id] = {'ocr': ocr_text}
    store_data(images_description, 'data_ocr')

# BLIP background captioning 
# processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
# model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")

# for img in images :
#     post_id = int(img.replace('post_','').replace('_img.jpg',''))
    
#     image = Image.open(img)
#     inputs = processor(img, return_tensors="pt")
#     out = model.generate(**inputs, max_new_tokens = 150)

#     caption = processor.decode(out[0], skip_special_tokens=True)
#     print(img, post_id, caption)

#     images_description[post_id] = {'caption': caption}
#     store_data(images_description, 'data_ocr')

