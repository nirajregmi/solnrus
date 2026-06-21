import requests
from bs4 import BeautifulSoup
import re

url = "https://www.jamrockmuseum.com/education/100-jamaican-proverbs-and-their-meanings/"
html = requests.get(url, timeout=20).text
soup = BeautifulSoup(html, "html.parser")

proverbs = []
for li in soup.find_all("li"):
    text = " ".join(li.get_text(" ", strip=True).split())
    if not text:
        continue
    # Heuristic: keep lines that look like proverb entries and strip meanings after dash/colon
    if re.search(r"[A-Za-z]", text):
        proverb = re.split(r"\s[-:]\s", text, maxsplit=1)[0].strip()
        if proverb and proverb not in proverbs:
            proverbs.append(proverb)

with open("jamaican_proverbs_only.txt", "w", encoding="utf-8") as f:
    for p in proverbs:
        f.write(p + "\n")

print(f"Saved {len(proverbs)} proverbs to jamaican_proverbs_only.txt")