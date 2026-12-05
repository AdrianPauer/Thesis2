import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import json
import re

# common setting for requests
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
}
def save_soup(soup, file="page"):
    with open(file + ".html", "w", encoding="utf-8") as f:
        f.write(soup.prettify())


def get_html_from_url(archive_url):
    # get html from website in more secure way
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir="user_data",
            headless=False
        )

        page = browser.new_page()
        page.goto( archive_url,timeout=30000,wait_until="domcontentloaded")
        page.wait_for_timeout(1000)

        #print("inputs:", page.locator("input").count())
        # email = page.query_selector('input[id="_r_4_"]')
        # password = page.query_selector('input[id="_r_8_"]')
        #
        # print(email)
        # print(password)
        # email.fill('adrian.pauer227@gmail.com')
        # password.fill('alinkoa333')

        # page.keyboard.type('adrian.pauer227@gmail.com')
        # page.keyboard.press("Tab")
        # page.keyboard.type('alinkoa333')
        # page.keyboard.press('Enter')

        # page.locator("_r_4_").fill('adrian.pauer227@gmail.com')
        # page.locator("_r_8_").fill('alinkoa333')
        # page.get_by_role("button",name="Přihlásit se", exact=True).click()

        counter = 0

        while True:
            # Give Facebook a moment to render/load content
            page.wait_for_timeout(1000)

            # Get the current HTML
            html = page.content()
            soup = BeautifulSoup(html, "html.parser")
            save_soup(soup)
            result = soup.find_all("div", attrs={"data-ad-preview": "message"})

            if not result:
                result = soup.find_all("div",attrs={"data-ad-rendering-role": "story_message"})

            print([i.get_text(" ", strip=True) for i in result])

            # Scroll
            page.mouse.wheel(0, 500)
            counter += 1

            if counter >= 100:
                break

        browser.close()


def extract_post(post_link):
    html_text = get_html_from_url(post_link)
    soup = BeautifulSoup(html_text, "html.parser")
    save_soup(soup)
    result = soup.find_all('div', attrs={'data-ad-preview': "message"})
    if result is None:
        result = soup.find_all('div', attrs={"data-ad-rendering-role": "story_message"})

    print(result)
    # image = soup.find('img', attrs={"data-imgperflogname": "feedImage"})
    # if image:
    #     image_src = image['src']
    # else: image_src = None
    #
    # if result:
    #     post_text = result.get_text()
    # else:
    #     post_text = 'post link not processed'
    # return post_text, image_src


def store_data(data, file='data'):
    with open(file + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
links = ['https://www.facebook.com/ceskatelevize?locale=cs_CZ']

get_html_from_url('https://www.facebook.com/ceskatelevize?locale=cs_CZ')