import asyncio

import aiohttp
import pandas as pd
from typing import Optional

QUERY = "пальто из натуральной шерсти"
SEARCH_DELAY = 2.0  # задержка между страницами поиска


async def get_basket_id(article: int) -> Optional[int]:
    """Определение айди баскета по артикулу"""
    # Словарь с данными по баскетам {"basket_id": диапазон артикулов для данного баскета}.
    # Имеется только часть баскетов, которые успел проанализировать,
    # для остальных баскетов и более точных диапазонов нужно больше времени, но сути это не меняет.
    baskets = {
        "03": range(30, 39),
        "10": range(140, 149),
        "12": range(170, 179),
        "16": range(240, 259),
        "17": range(260, 269),
        "18": range(300, 309),
        "19": range(310, 329),
        "22": range(380, 389),
        "23": range(400, 429),
        "24": range(430, 439),
        "26": range(480, 489),
        "27": range(490, 499),
        "28": range(520, 549),
        "29": range(570, 589),
        "30": range(590, 609),
        "31": range(620, 639),
        "34": range(710, 719)
    }

    article_cut = int(str(article)[:-6])
    for basket_id, basket_range in baskets.items():
        if article_cut in basket_range:
            return basket_id

    return None


async def search_page(session: aiohttp.ClientSession, page: int) -> Optional[list[dict]]:
    """Получение товаров по поисковому запросу"""
    url = "https://search.wb.ru/exactmatch/ru/common/v18/search"
    params = {
        "query": QUERY,
        "page": page,
        "appType": 1,
        "curr": "rub",
        "lang": "ru",
        "locale": "ru",
        "resultset": "catalog",
        "dest": -1257786
    }
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    try:
        async with session.get(url, params=params, headers=headers, timeout=10) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            products = data.get("products", [])
            if not products:
                return None
            articles = []
            for product in products:
                article = product.get("id")
                articles.append(article)
    except:
        return None


async def get_card_json(session: aiohttp.ClientSession, article: int) -> Optional[dict]:
    """Получение card.json от wb"""
    basket_id = await get_basket_id(article)
    vol = str(article)[:-5]
    part = str(article)[:-3]
    url = f"https://basket-{basket_id}.wbbasket.ru/vol{vol}/part{part}/{article}/info/ru/card.json"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    try:
        async with session.get(url, headers=headers) as resp:
            if resp.status == 200:
                return await resp.json()
    except:
        return None


def extract_product_data(article: int, card: dict) -> dict:
    """Получение необходимых данных"""
    name = card.get("imt_name")
    description = card.get("description")
    options = card.get("options")
    seller = card.get("selling").get("brand_name")
    seller_id = card.get("selling").get("supplier_id")
    sizes = []
    sizes_list = card.get("sizes_table", {}).get("values", [])
    for size in sizes_list:
        sizes.append(size.get("tech_size"))

    return {
        "url": f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
        "article": article,
        "name": name,
        "description": description,
        "options": options,
        "seller": seller,
        "seller_url": f"https://www.wildberries.ru/seller/{seller_id}",
        "sizes": ", ".join(sizes)
    }


async def process_card(session: aiohttp.ClientSession, article: int) -> Optional[dict]:
    """Обработка карточки товара"""
    card = await get_card_json(session, article)
    if card:
        return extract_product_data(article, card)
    return None


async def main():
    async with aiohttp.ClientSession() as session:

        # Сбор всех артикулов
        all_articles = []
        page = 1
        while True:
            articles = await search_page(session, page)
            if not articles:
                break
            all_articles.extend(articles)
            page += 1
            await asyncio.sleep(SEARCH_DELAY)

        if not all_articles:
            return

        # Обработка карточек товаров
        results = []
        for article in set(all_articles):
            result = await process_card(session, article)
            if result:
                results.append(result)

        if not results:
            return

        # Перевод в XLSX формат
        df = pd.DataFrame(results)
        df.to_excel("wildberries.xlsx", index=False)


if __name__ == "__main__":
    asyncio.run(main())