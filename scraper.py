import requests
from bs4 import BeautifulSoup
import os
import re
import time
import sys
import concurrent.futures
from multiprocessing import Value, Lock

sys.stdout.reconfigure(encoding='utf-8')

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
    'Accept-Language': 'ru,en;q=0.9,en-GB;q=0.8,en-US;q=0.7',
    'Referer': 'https://www.myinstants.com/ru/',
    'Sec-Ch-Ua': '"Not)A;Brand";v="8", "Chromium";v="138", "Microsoft Edge";v="138"',
    'Sec-Ch-Ua-Mobile': '?0',
    'Sec-Ch-Ua-Platform': '"Windows"',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'same-origin',
    'Sec-Fetch-User': '?1',
    'Upgrade-Insecure-Requests': '1',
    'Cookie': '_ga=GA1.1.999200806.1754170598; username=dustmitesp; messages=.eJxVjNsKgCAQRH9F9lmi1KC-pUTKLAq6wNr_R2NQvZw9DLPTNOTcwvvm1sDcTYFkLlUpqT1zo_RNU9zUI1giqeADvIfXAkchQkkH0IjP9y9KI_6dTYOPezGcHNc5Bj4ykkTWXulGMcw:1uiKKk:nwDzNOFz6tQuVICpyI8DZy0nEm_X1mDatCmO1yEsq_4; sessionid=g4onmawa1t8ufagt92cf1ledy9dvls0r; csrftoken=gFXObCjZkhpgLM8FUOzDX9630viiHxn8; _ga_M29CQ4QLX7=GS2.1.s1754170597$o1$g1$t1754173428$j60$l0$h0; _ga_B5KMP1B2M4=GS2.1.s1754170597$o1$g1$t1754173428$j60$l0$h0',
}

def download_sound(sound_url, safe_filename, save_path, downloaded_count, lock):
    try:
        file_path = os.path.join(save_path, safe_filename)
        if os.path.exists(file_path):
            return

        with requests.Session() as s:
            s.headers.update(HEADERS)
            sound_response = s.get(sound_url, timeout=15)
            sound_response.raise_for_status()

            with open(file_path, 'wb') as f:
                f.write(sound_response.content)

            with lock:
                downloaded_count.value += 1
            print(f"Downloaded ({downloaded_count.value}): {safe_filename}")

    except requests.exceptions.RequestException as e:
        print(f"--> Failed to download {safe_filename}: {e}")

def scrape_myinstants(categories, save_path, max_pages_per_category=50):
    """
    scrapes sound effects from a list of categories, going through a set number of pages for each.
    """
    if not os.path.exists(save_path):
        os.makedirs(save_path)

    downloaded_files = set(os.listdir(save_path))
    downloaded_count = Value('i', len(downloaded_files))
    lock = Lock()

    print(f"Starting scraper. Found {downloaded_count.value} existing files.")

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        for category in categories:
            print(f"\n--- Scraping Category: {category} ---")
            base_url = f"https://www.myinstants.com/ru/categories/{category}/"

            for page_num in range(1, max_pages_per_category + 1):
                url = f"{base_url}?page={page_num}"
                print(f"Scraping page {page_num}/{max_pages_per_category} for '{category}'...")

                try:
                    response = requests.get(url, headers=HEADERS, timeout=10)
                    if response.status_code == 404:
                        print(f"Category '{category}' has less than {max_pages_per_category} pages. Moving to next category.")
                        break 
                    response.raise_for_status()
                except requests.exceptions.RequestException as e:
                    print(f"Error fetching {url}: {e}. Skipping page.")
                    continue

                soup = BeautifulSoup(response.text, 'html.parser')
                sound_divs = soup.find_all('div', class_='instant')

                if not sound_divs:
                    print(f"No sounds on page {page_num} for '{category}'. Moving to next category.")
                    break

                futures = []
                for div in sound_divs:
                    button = div.find('button', class_='small-button')
                    if button and 'onclick' in button.attrs:
                        # Corrected regex to extract only the MP3 path
                        match = re.search(r"play\('(/media/sounds/.*?\.mp3)'", button['onclick'])
                        if match:
                            sound_path = match.group(1)
                            sound_url = 'https://www.myinstants.com' + sound_path
                            
                            instant_link = div.find('a', class_='instant-link')
                            sound_name = instant_link.text.strip() if instant_link else f"sound_{time.time()}"
                            
                            clean_name = re.sub(r'\s+', ' ', sound_name)
                            safe_filename = re.sub(r'[^a-zA-Z0-9 ._-]', '', clean_name).strip() + '.mp3'

                            if safe_filename not in downloaded_files:
                                downloaded_files.add(safe_filename)
                                future = executor.submit(download_sound, sound_url, safe_filename, save_path, downloaded_count, lock)
                                futures.append(future)
                
                concurrent.futures.wait(futures)
                time.sleep(0.5)

    print(f"\n--- Scraping complete. Total files in directory: {len(os.listdir(save_path))} ---")

if __name__ == '__main__':
    CATEGORIES_TO_SCRAPE = ['sound%20effects', 'viral', 'pranks'] # <==== EDIT THIS
    SAVE_DIRECTORY = 'data/raw' # <==== and this

    save_path = os.path.abspath(SAVE_DIRECTORY)
    
    print(f"Output directory: {save_path}")
    scrape_myinstants(CATEGORIES_TO_SCRAPE, save_path)