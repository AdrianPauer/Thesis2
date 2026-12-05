import json
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import json

def save_soup(soup, file="page"):
    with open(file + ".html", "w", encoding="utf-8") as f:
        f.write(soup.prettify())

def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_image_from_url(url):
    # get html from website in more secure way
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir="user_data",
            headless=False
        )
        img = browser.request.get(url).body()
        # page = browser.new_page()
        # try :
        #     page.goto(url, timeout=100000, wait_until="networkidle")
        # except PlaywrightTimeoutError:
        #     pass
        # img = browser.request.get()
        browser.close()
        return img

def save_image(img, post_index):
    with open(f'images/post_{post_index}_img.jpg', "wb") as f:
        f.write(img)

def get_html_from_url(archive_url):
    # get html from website in more secure way 
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir="user_data",
            headless=False
        )
        page = browser.new_page()
        try :
            page.goto(archive_url, timeout=30000, wait_until="networkidle")
        except PlaywrightTimeoutError:
            pass

        html = page.content()
        browser.close()
        return html
    
def get_image_url(post_url, index):
    img_response = None
    if 'mvau.lt' in post_url:
        response = requests.get(post_url, headers=headers)
        article_html = response.text
        soup = BeautifulSoup(article_html,"html.parser")
        
        image = soup.find('img', attrs={'class':"archive-item__body-media__image"})
        if image: 
            src = image['src']
            img_response = requests.get(src)
        
    elif "www.facebook.com" in post_url and 'plugins' in post_url:
        html_text = get_html_from_url(post_url)
        soup = BeautifulSoup(html_text,"html.parser")
        
        image = soup.find('img', class_="_1p6f _1p6g img")
        if image:
            src = image['src']
            img_response = requests.get(src)

    elif ("facebook" in post_url) and ('photo'in post_url):
        html_text = get_html_from_url(post_url)
        soup = BeautifulSoup(html_text,"html.parser")
        
        save_soup(soup)
        image = soup.find('img', attrs={"data-visualcompletion" : "media-vc-image"})
        if image:
            src = image['src']
            img_response = requests.get(src)
    

    elif ("www.facebook.com" in post_url) or ('m.facebook' in post_url) or ('web.facebook' in post_url):
        # also for ghost archive

        html_text = get_html_from_url(post_url)
        soup = BeautifulSoup(html_text,"html.parser")    
        
        image = soup.find('img', attrs={"data-imgperflogname" : "feedImage"})
        
        if image:
            src = image['src']
            img_response = requests.get(src)
    
    if  img_response is None or img_response.status_code != 200:
            return 'link not processed'
    else:
        save_image(img_response.content, index)
        return 'ok'
    


data = load_data('data/final_data')

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
}

image_satuses = load_data('image_statuses')
processed = [int(k) for k,v in image_satuses.items()]

for i in range(len(data)):
    if i in processed: continue
    print(i)
    value = data[str(i)]

    img_url = value['img_src']
    post_url = value['post_url']
    
    if img_url is None:
        image_satuses[i] = None
        continue
    if post_url is None:
        image_satuses[i] = 'link not processed'
        continue

    print(post_url)
    status = get_image_url(post_url,i)
    image_satuses[i] = status
    print(status)
    print(100*'-')
    store_data(image_satuses,'image_statuses')
    


