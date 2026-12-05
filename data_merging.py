import json 
def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# data = load_data('data_cedmo_csv')

# valid,imgs = 0,0
# for i in range(len(data)):
#     if data[str(i)]['post_text'] != "post link not processed" :
#         valid += 1
#     if data[str(i)]['post_text'] == "post link not processed" and data[str(i)]['img_src'] is not None:
#         imgs +=1 

# print(valid)
# print(imgs)

# sk_data, cz_data, csv_data, en_data = load_data('data/data_cedmo_sk'), load_data('data/data_cedmo_cz1'), load_data('data/data_cedmo_csv'), load_data('data/data_cedmo_en')

# final_data = dict()
# count = 0

# for data in sk_data,cz_data,en_data,csv_data:
#     for i in range(len(data)):
#         value = data[str(i)]
#         post_text = value['post_text']
#         img_url = value['img_src']

#         if (post_text != "post link not processed" or img_url is not None) :
#             final_data[count] = value
#             count += 1
#     print(count)

# store_data(final_data, 'data/final_data')

# final_data = load_data('data/final_data')
# ocr_data = load_data('data_ocr')
#
# for k in final_data.keys():
#     ocr_result = None
#     if k in ocr_data:
#         ocr_result = ocr_data[k]['ocr']
#     final_data[k]['ocr'] = ocr_result
# store_data(final_data, 'data/final_data')








    

