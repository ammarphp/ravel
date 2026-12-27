"""One-off: the model pages of the FeynRules site, from the saved page texts, reduced to what the index uses (title or the first words, categories, arXiv
numbers cited, the first 350 characters of the description). The result is recipes/models/pages.json.
    make-pages.py catalogue.json pages.json"""
import json, re, sys

pages = {}
for name, v in json.load(open(sys.argv[1])).items():
    text = re.sub(r"^\s*class=\"trac-content borderless\">\s*", "", v["text"]).replace("​", "")
    m = re.search(r"(?:Description of the models?|Model Description|Abstract|Description)\s*:?\s*", text, re.I)
    desc = re.sub(r"\s+", " ", text[m.end():] if m else text).strip()[:350]
    title = v["title"] or re.split(r"\s+(?:Authors?|Contacts?|Description|Model|Abstract|Introduction)\b", re.sub(r"\s+", " ", text), 1)[0][:90]
    pages[name] = dict(title=title, cats=v["cats"], arxiv=v["arxiv"], desc=desc)
json.dump(pages, open(sys.argv[2], "w"), indent=0, sort_keys=True, ensure_ascii=False)
print(len(pages), "pages")
