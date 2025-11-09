# ------------------------------------------------------------
#  Quotes to Scrape → Graphe de relations (Citation → Auteur → Tag)
#  FONCTIONNEL – 100 citations, 50 auteurs, GraphML exporté
# ------------------------------------------------------------
import requests
from bs4 import BeautifulSoup
import networkx as nx
from collections import Counter

author_cache: dict[str, dict] = {}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

def get_soup(url: str) -> BeautifulSoup:
    r = requests.get(url, headers=HEADERS, timeout=30, allow_redirects=True)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def extract_quotes(soup: BeautifulSoup) -> list[dict]:
    quotes = []
    for div in soup.select("div.quote"):
        text = div.select_one("span.text").get_text(strip=True)
        author = div.select_one("small.author").get_text(strip=True)
        about_a = div.select_one('span a[href^="/author/"]')
        about_link = about_a["href"] if about_a else ""
        if about_link and not about_link.endswith('/'):
            about_link += '/'
        author_url = "https://quotes.toscrape.com" + about_link
        tags = [a.get_text(strip=True) for a in div.select("div.tags a.tag")]

        if text and author:
            quotes.append({"text": text, "author": author, "author_url": author_url, "tags": tags})

    return quotes

def scrape_all_quotes() -> list[dict]:
    all_quotes = []
    page = 1
    while True:
        url = f"https://quotes.toscrape.com/page/{page}/" if page > 1 else "https://quotes.toscrape.com/"
        soup = get_soup(url)
        page_quotes = extract_quotes(soup)
        if not page_quotes:
            break
        all_quotes.extend(page_quotes)
        page += 1
    print(f"→ {len(all_quotes)} citations extraites au total")
    return all_quotes

def get_author_info(author_url: str) -> dict:
    if not author_url.endswith('/'):
        author_url += '/'
    if author_url in author_cache:
        return author_cache[author_url]

    try:
        soup = get_soup(author_url)
    except requests.exceptions.HTTPError:
        return {"name": "Inconnu", "bio": "", "born": "", "died": ""}

    name = soup.select_one("h3.author-title")
    name = name.get_text(strip=True) if name else "Inconnu"
    bio_div = soup.select_one("div.author-description")
    bio = bio_div.get_text(strip=True) if bio_div else ""
    born_date = soup.select_one("span.author-born-date")
    born_loc = soup.select_one("span.author-born-location")
    born = f"{born_date.get_text(strip=True)} {born_loc.get_text(strip=True)}" if born_date and born_loc else ""
    died = ""
    died_span = soup.find("span", string=lambda t: t and "Died" in t)
    if died_span:
        died = died_span.get_text(strip=True).replace("Died:", "").strip()

    info = {"name": name, "bio": bio, "born": born, "died": died}
    author_cache[author_url] = info
    return info

# --- Exécution ---
quotes = scrape_all_quotes()
author_infos = {}
for q in quotes:
    url = q["author_url"]
    if url not in author_infos:
        author_infos[url] = get_author_info(url)

print(f"→ {len(author_infos)} auteurs uniques (cache actif)")

author_counter = Counter(q["author"] for q in quotes)
print("\nTop 5 auteurs les plus cités :")
for author, cnt in author_counter.most_common(5):
    print(f"   • {author} : {cnt} citation(s)")

G = nx.MultiDiGraph()
for idx, q in enumerate(quotes, start=1):
    q_node = f"Q{idx}"
    # CORRECTION : tags en string pour GraphML
    G.add_node(q_node, type="quote", text=q["text"], tags=','.join(q["tags"]))
    a_node = q["author"]
    a_info = author_infos[q["author_url"]]
    G.add_node(a_node, type="author", **a_info)
    G.add_edge(q_node, a_node, relation="by")
    for tag in q["tags"]:
        t_node = f"T_{tag}"
        G.add_node(t_node, type="tag", name=tag)
        G.add_edge(q_node, t_node, relation="has")
        G.add_edge(a_node, t_node, relation="tagged_in", via=q_node)

print(f"\nGraphe : {G.number_of_nodes()} nœuds, {G.number_of_edges()} arêtes")
nx.write_graphml(G, "quotes_graph.graphml")
print("\nFichier 'quotes_graph.graphml' créé → ouvrez-le avec Gephi !")

