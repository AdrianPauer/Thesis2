import json
def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

def save_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
aktualne = load_data('aktualne_cz')
ct24 = load_data('ct24')
idnes = load_data('iDnes')

merged_data = {}
counter  = 0

for dataset in [aktualne, ct24, idnes]:
    for post in dataset:
        if post['text'] == '': continue
        merged_data[counter] = {}
        merged_data[counter]['url'] = post['url']
        merged_data[counter]['post_text'] = post['text']

        ocr = post['media'][0].get('ocrText', None)
        if ocr:
            ocr = ocr.replace('"', '').replace('May be an image of text that says ',''  ).replace('\'','')

        merged_data[counter]['image_ocr'] = ocr
        merged_data[counter]['dezinformation'] = False
        counter += 1

save_data(merged_data,'positive_posts')



