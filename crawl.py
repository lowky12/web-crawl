import asyncio
import aiohttp
import requests

from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup


def normalize_url(url: str) -> str:
    parsed_url = urlparse(url)
    full_path = f"{parsed_url.netloc}{parsed_url.path}"
    full_path = full_path.rstrip("/")
    return full_path.lower()


def get_urls_from_html(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links = soup.find_all("a")

    urls = []

    for l in links:
        if href := l.get("href"):
            try:
                absolute_url = urljoin(base_url, href)
                urls.append(absolute_url)
            except Exception as e:
                print(f"{str(e)}: {href}")

    return urls


def get_html(url):
    try:
        response = requests.get(url)
    except Exception as e:
        raise Exception(f"network error while fetching {url}: {e}")

    if response.status_code >= 400:
        raise Exception(f"got HTTP error: {response.status_code} {response.reason}")

    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type:
        raise Exception(f"got non-HTML response: {content_type}")

    return response.text


def crawl_page(base_url, current_url: str = None, pages: dict[str, int] = None):
    if current_url is None:
        current_url = base_url

    if pages is None:
        pages = {}

    base_url_obj = urlparse(base_url)
    current_url_obj = urlparse(current_url)
    if current_url_obj.netloc != base_url_obj.netloc:
        return pages

    normalized_url = normalize_url(current_url)

    if normalized_url in pages:
        pages[normalized_url] += 1
        return pages

    pages[normalized_url] = 1

    print(f"crawling {current_url}")
    try:
        html = get_html(current_url)
    except Exception as e:
        print(f"Error fetching HTML from {normalized_url}: {str(e)}")
        return pages

    next_urls = get_urls_from_html(html, base_url)
    for next_url in next_urls:
        pages = crawl_page(base_url, next_url, pages)

    return pages


def print_report(pages: dict[str, int], base_url: str):
    print("=============================")
    print(f"  REPORT for {base_url}")
    print("=============================")

    for k, v in {k: v for k, v in sorted(pages.items(), key=lambda item: item[1], reverse=True)}.items():
        print(f"Found {v} internal links to {k}")
    
async def crawl_site_async(base_url, max_concurrency, max_pages):
    async with AsyncCrawler(base_url, max_concurrency, max_pages) as crawler:
        return await crawler.crawl()


class AsyncCrawler:
    def __init__(self, base_url, max_concurrency, max_pages) -> None:
        self.base_url = base_url
        self.base_domain = urlparse(base_url).netloc
        self.pages: dict[str, int] = {}
        self.max_pages = max_pages
        self.lock = asyncio.Lock()
        self.max_concurrency = max_concurrency
        self.semaphore = asyncio.Semaphore(self.max_concurrency)
        self.session: aiohttp.ClientSession = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()

    async def add_page_visit(self, normalized_url):
        async with self.lock:
            if normalized_url in self.pages:
                self.pages[normalized_url] += 1
                return False

            self.pages[normalized_url] = 1
            return True

    async def get_html(self, url):
        try:
            async with self.session.get(url) as response:
                if response.status >= 400:
                    print(f"Error: HTTP {response.status} for {url}")
                    return None

                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type:
                    print(f"Error: Non-HTML content {content_type} for {url}")
                    return None

                return await response.text()
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None

    async def crawl_page(self, current_url: str = None):
        async with self.lock:
            if len(self.pages) >= self.max_pages:
                print("Reached maximum number of pages to crawl.")
                return

        current_url_obj = urlparse(current_url)
        if current_url_obj.netloc != self.base_domain:
            return

        normalized_url = normalize_url(current_url)

        is_new = await self.add_page_visit(normalized_url)
        if not is_new:
            return

        async with self.semaphore:
            print(f"Crawling {current_url} (Active: {self.max_concurrency - self.semaphore._value})")
            html = await self.get_html(current_url)
            if html is None:
                return

            next_urls = get_urls_from_html(html, self.base_url)

        tasks = []
        for next_url in next_urls:
            tasks.append(asyncio.create_task(self.crawl_page(next_url)))

        if tasks:
            await asyncio.gather(*tasks)

    async def crawl(self):
        await self.crawl_page(self.base_url)
        return self.pages
