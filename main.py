import sys
import asyncio

from crawl import crawl_page, crawl_site_async, print_report


async def main():
    if len(sys.argv) < 4:
        print("usage python main.py <base_url> <max_concurrency> <max_pages>")
        sys.exit(1)
    if len(sys.argv) > 4:
        print("too many arguments provided")
        sys.exit(1)

    base_url = sys.argv[1]

    if not sys.argv[2].isdigit():
        print("max_concurrency must be an integer")
        sys.exit(1)
    if not sys.argv[3].isdigit():
        print("max_pages must be an integer")
        sys.exit(1)

    max_concurrency = int(sys.argv[2])
    max_pages = int(sys.argv[3])

    print(f"starting crawl of: {base_url}")
    pages = await crawl_site_async(base_url, max_concurrency, max_pages)

    for k, v in pages.items():
        print(f"{k}: {v}")

    print_report(pages, base_url)

    sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())
