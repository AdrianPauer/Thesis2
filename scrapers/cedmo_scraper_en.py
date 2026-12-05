import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import json
import re


data = dict()

# common setting for requests
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
}

def get_articles_links():

    main_url = "https://cedmohub.eu/fact-checking/archives/"
    # response = requests.get(main_url, headers=headers)
    # html = response.text

    html = get_html_from_url(main_url)
    soup = BeautifulSoup(html, "html.parser")
    
    article_links = []
    for link in soup.find_all('a'):
        article_link = link.get('href')
        if (article_link is not None) and (article_link[0] == '/'):
            article_links.append(article_link)
    
    print(len(article_links))
    # with open("links_en.json", "w") as f:
    #     json.dump(article_links, f, indent=4)
    return

def get_html_article(url):
    # returns html of url website + cedmo web url 
    article_url = 'https://cedmohub.eu' + url 

    response = requests.get(article_url, headers=headers)
    article_html = response.text
    return article_html,article_url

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

def scrape_from_archive(url):
    if url is None: return False, None
    
    result = None
    if 'archive' in url :
        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")
        
        result = soup.find_all("span",style=re.compile("rgb"), dir = re.compile("auto"))
        if len(result) >= 6: result = result[5]
        else: result = None
        
    if result:
        if len(result.get_text()) > 50 :

            return result.get_text()
        else: 
            return 'post link not processed'
    else: 
        return 'post link not processed'


def save_soup(soup, file="page"):
    with open(file + ".html", "w", encoding="utf-8") as f:
        f.write(soup.prettify())
    

def not_valid(link):
    return 'cedmo' in link

def get_link_to_original_article(soup):
    # extract link to original article from soup instance of cedmo article
    result = soup.find('a', string=re.compile(".*[Pp]ost.*"))
    # if result is None or not_valid(result['href']):
    #     result = soup.find('a', string=re.compile("here"))
    if result is None or not_valid(result['href']):
        result = soup.find('a', string=re.compile("[Ff]acebook"))
    

    #  search for fb link through whole web page
    if result is None or not_valid(result['href']):
        fb_pattern = re.compile(
            r"https://www\.facebook\.com/.+/posts/.+",
            re.I)  
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if fb_pattern.search(href):
                orig_url = href
                return orig_url
            
            if 'https://perma.cc' in href or 'https://archive' in href or 'https://mvau.lt' in href or "https://ghostarchive" in href or "https://web.archive" in href:
                print('orig from look over')
                orig_url = href
                return orig_url

        # no match 
        return None
    else:
        orig_url = result['href']
        return orig_url

    
def extract_post_link(url):
    # returns a link to post from ARCHIVE website - perma.cc, archive.is/ph
    if url is None: return 

    post_link = None
    if ('archive.ph' in url)  or ('archive.is' in url) or ('archive.md' in url) or ('ghostarchive' in url):
        html_text = get_html_from_url(url)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.select_one('input')
        post_link = result['value']
    
    if 'perma.cc' in url:
        response = requests.get(url, headers=headers)
        article_html = response.text
        soup = BeautifulSoup(article_html,"html.parser")
        span = soup.select_one("div a span")
        href = span.find_parent("a")["href"]
        post_link = href

    if post_link != None:
        return post_link
    else:
        return url

def extract_post(post_link):
    # returns post text from 'post_link' url if possible

    post_text, image_src = None,None
    if post_link is None : return post_text,image_src

    result = None
    if 'mvau.lt' in post_link:
        response = requests.get(post_link, headers=headers)
        article_html = response.text
        soup = BeautifulSoup(article_html,"html.parser")
        result = soup.find('div', attrs = {'class':"archive-item__body-caption-content"})
        
        if result:
            post_text = result.get_text()
        
        image = soup.find('img', attrs={'class':"archive-item__body-media__image"})
        if image:
            image_src = image['src']

    elif "www.facebook.com" in post_link and 'plugins' in post_link:
        html_text = get_html_from_url(post_link)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.find('div', attrs={"data-testid": "post_message"})
        
        image = soup.find('img', class_="_1p6f _1p6g img")
        if image:
            image_src = image['src']

    elif ("facebook" in post_link) and ('photo'in post_link):
        html_text = get_html_from_url(post_link)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.find_all("span", attrs= {"class": "x193iq5w xeuugli x13faqbe x1vvkbs x1xmvt09 x1lliihq x1s928wv xhkezso x1gmr53x x1cpjm7i x1fgarty x1943h6x xudqn12 x3x7a5m x6prxxf xvq8zen xo1l8bm xzsf02u",
                                               "dir" : 'auto'})
        if len(result) >= 2: result = result[1]
        else: result = None

        image = soup.find('img', attrs={"data-visualcompletion" : "media-vc-image"})
        if image:   
            image_src = image['src']
        
    elif ("www.facebook.com" in post_link) or ('m.facebook' in post_link) or ('web.facebook' in post_link):
        # also for ghost archive

        html_text = get_html_from_url(post_link)
        soup = BeautifulSoup(html_text,"html.parser")

        result = soup.find('div', attrs= {'data-ad-preview' :"message"})
        if result is None:
            result = soup.find('div', attrs={"data-ad-rendering-role" : "story_message"})         
        
        image = soup.find('img', attrs={"data-imgperflogname" : "feedImage"})
        if image:
            image_src = image['src']
    
        
    elif "web.archive" in post_link:
        html_text = get_html_from_url(post_link)
        soup = BeautifulSoup(html_text,"html.parser")
        result = soup.find('div', attrs={"data-testid": "post_message"})
        
    if result:
        post_text = result.get_text()
    else:
        post_text = 'post link not processed'
    return post_text, image_src


def store_data(data,file = 'data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_debunk_text_and_original_link():
    with open("links_en.json", "r") as f:
        article_links = json.load(f)
    
    options = ['h6','h6 strong','h6.lead','strong span.perex','p strong']

    for i,url_a in enumerate(article_links[::-1]):
        
        url = 'https://cedmohub.eu' + url_a
        html = get_html_from_url(url)
        soup = BeautifulSoup(html, "html.parser")
        print(i, url)

        for expression in options:
            result = soup.select_one(expression)
            if result != None: 
                break
        if result is None or len(result.get_text().strip()) < 100 :
            result = soup.find_all('p',class_ = None)
            if result : result = result[1]
        
        if result.find('a'): 
            url_to_original_article = result.find('a')['href']
        else:
            url_to_original_article = get_link_to_original_article(soup)

        print('orig url :' , url_to_original_article)
        print('debunk: ', result.get_text())

        post_link = extract_post_link(url_to_original_article)
        print('post_link :', post_link)

        post_text,image_src = extract_post(post_link)
        print('post_text :', post_text)
        print('image: ', image_src)

        print(100 * '*')

        data[i] = { 'url': url,
                    'archive_url' : url_to_original_article,
                    'post_url': post_link,
                    'img_src': image_src,
                    'debunk_text': result.get_text(),
                    'post_text': post_text,
                    }
        
        
        #store_data(data,'cedmo_data_en')

# postprocessing
def load_data(file='data'):
    with open(file + ".json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return data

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

data = load_data('cedmo_data_en')

for j in range(len(data)):
    i = str(j)
    arch_url = data[i]['archive_url']
    post_link = data[i]['post_url']
    post_text = data[i]['post_text']
    if arch_url is None:
        continue     
    
    elif post_text == "post link not processed" and data[i]['img_src'] is None:
        if 'facebook' in post_link and 'developers' not in post_link:
            if ('/archive' in arch_url) and ('ghost' not in arch_url) :
                print(arch_url)
                print(post_link)

                p_text = scrape_from_archive(arch_url)
                #data[i]['post_text'] = p_text
                print(p_text)
                print(100 * '-')

        # if ('/archive' in arch_url) and ('ghost' not in arch_url) :
        #     p_text = scrape_from_archive(arch_url)
        #     data[i]['post_text'] = p_text
        #     print(p_text)
        #     print(100 * '-')
        #     continue
        
        # if ('facebook' in post_link) and ('photo') in post_link:
        #     p_text,image_src = extract_post(post_link)
        #     data[i]['img_src'] = image_src
        #     data[i]['post_text'] = p_text
        #     print(p_text,image_src)
        #     print(100 * '-')
        #     continue
    
        # elif ('/archive' in arch_url) and ('ghost' not in arch_url):
        #     p_text = scrape_from_archive(arch_url)
        #     data[i]['post_text'] = p_text
        #     print(p_text,None)
        #     print(100 * '-')




        