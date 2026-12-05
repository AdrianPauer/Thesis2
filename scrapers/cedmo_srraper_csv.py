
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import pandas as pd
import json
import re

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

def get_debunked_tex(url):
    headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
    }

    response = requests.get(url, headers=headers)
    article_html = response.text
    
    soup = BeautifulSoup(article_html,"html.parser")
    save_soup(soup)
    result = soup.find('span', class_ = 'perex')
    
    if result:
        return result.get_text()
    else:
        print('debunked text not found ',url )
        return None
    

def save_soup(soup, file="page"):
    with open(file + ".html", "w", encoding="utf-8") as f:
        f.write(soup.prettify())

def facebook_scraper(url):
    post_text,image_src= None,None 
    
    result = None
    if 'photo' in url:

        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.find_all("span", attrs= {"class": "x193iq5w xeuugli x13faqbe x1vvkbs x1xmvt09 x1lliihq x1s928wv xhkezso x1gmr53x x1cpjm7i x1fgarty x1943h6x xudqn12 x3x7a5m x6prxxf xvq8zen xo1l8bm xzsf02u",
                                               "dir" : 'auto'})
        if len(result) >= 2: result = result[1]
        else: result = None

        image = soup.find('img', attrs={"data-visualcompletion" : "media-vc-image"})
        if image:   
            image_src = image['src']
    
    elif ('post' in url) or ('story' in url) or ('permalink' in url) or ('video' in url):   

        # post, story, permalink, video
        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")

        result = soup.find('div', attrs= {'data-ad-preview' :"message"})
        if result is None:
            result = soup.find('div', attrs={"data-ad-rendering-role" : "story_message"})         
        
        image = soup.find('img', attrs={"data-imgperflogname" : "feedImage"})
        if image:
            image_src = image['src']
    
    if result:
        post_text = result.get_text()
    else:
        post_text = 'post link not processed'

    return post_text, image_src

def facebook_scraper(url):
    post_text,image_src= None,None 
    
    result = None
    if 'photo' in url:

        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.find_all("span", attrs= {"class": "x193iq5w xeuugli x13faqbe x1vvkbs x1xmvt09 x1lliihq x1s928wv xhkezso x1gmr53x x1cpjm7i x1fgarty x1943h6x xudqn12 x3x7a5m x6prxxf xvq8zen xo1l8bm xzsf02u",
                                               "dir" : 'auto'})
        if len(result) >= 2: result = result[1]
        else: result = None

        image = soup.find('img', attrs={"data-visualcompletion" : "media-vc-image"})
        if image:   
            image_src = image['src']
    
    elif ('post' in url) or ('story' in url) or ('permalink' in url) or ('video' in url):   

        # post, story, permalink, video
        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")

        result = soup.find('div', attrs= {'data-ad-preview' :"message"})
        if result is None:
            result = soup.find('div', attrs={"data-ad-rendering-role" : "story_message"})         
        
        image = soup.find('img', attrs={"data-imgperflogname" : "feedImage"})
        if image:
            image_src = image['src']
    
    if result:
        post_text = result.get_text()
    else:
        post_text = 'post link not processed'

    return post_text, image_src
    
    
def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

# data creation
# data = dict()
# csv_data = pd.read_csv('cedmo_excel_data.csv', na_values={'-'})
# for i in range(len(csv_data)):
    
#     row_i = csv_data.iloc[i]
#     demagog_url, fb_url = row_i['Článek Demagogu'], row_i['Link']
#     debunked_text = get_debunked_tex(demagog_url)
    
#     post_text, post_image = None,None
#     if pd.notna(fb_url) and 'facebook' in fb_url:
#         post_text, post_image = facebook_scraper(fb_url)
    
#     print(i, demagog_url)
#     print(fb_url)
#     print(post_text)
#     print(post_image)

#     print(100* '-')

#     data[i] = {'url': demagog_url,
#                'post_link': fb_url,
#                'debunked': debunked_text,
#                'post_text': post_text,
#                'image_src': post_image
#                }
    
# store_data(data,'cedmo_data_csv')

# dataset postprocessing 
# data = load_data('cedmo_data_csv')
# for i in range(len(data)):
#     if data[str(i)]['debunk_text'] is not None:
#         continue
#     demagog_url = data[str(i)]['url']
#     debunked_text = get_debunked_tex(demagog_url)

#     data[str(i)]['debunked_text'] = debunked_text
#     if data[str(i)]['post_text'] is None:
#         data[str(i)]['post_text'] = "post link not processed"




