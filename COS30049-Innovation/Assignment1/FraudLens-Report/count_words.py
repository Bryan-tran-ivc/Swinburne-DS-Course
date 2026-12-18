"""Count the words in Sections 1-8 of main.tex (the part the 3,000-word limit covers).

Cover page, contents, bibliography and appendices are excluded, as the brief allows.
Prints the body-text count and the count with figure and table captions included, and
writes the larger figure to wordcount.tex for the cover page.
"""
import re
from pathlib import Path

tex = Path(__file__).with_name("main.tex").read_text()
body = tex[tex.index(r"\section{Introduction}"): tex.index(r"\begin{thebibliography}")]
body = re.sub(r"(?<!\\)%.*", "", body)                                   # comments
captions = re.findall(r"\\caption\{((?:[^{}]|\{[^{}]*\})*)\}", body)
captions += [m[1] for m in re.findall(r"\\fig(\[[^\]]*\])?\{[^}]*\}\{((?:[^{}]|\{[^{}]*\})*)\}", body)]
for env in ("table", "figure", "tikzpicture"):                           # tables and diagrams
    body = re.sub(rf"\\begin\{{{env}\}}.*?\\end\{{{env}\}}", " ", body, flags=re.S)
body = re.sub(r"\\fig(\[[^\]]*\])?\{[^}]*\}\{(?:[^{}]|\{[^{}]*\})*\}", " ", body)


def words(text: str) -> int:
    text = re.sub(r"\\(cite[pt]?|ref|label|input|url)\{[^}]*\}", " ", text)
    text = re.sub(r"\$[^$]*\$", " x ", text)                             # maths counts as one word
    text = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", text)             # other commands
    text = re.sub(r"[{}~\\]", " ", text)
    return len([w for w in text.split() if re.search(r"[A-Za-z0-9]", w)])


n_body = words(body)
n_cap = sum(words(c) for c in captions)
print(f"body text: {n_body} words; captions: {n_cap}; total {n_body + n_cap}")
Path(__file__).with_name("wordcount.tex").write_text(f"{n_body + n_cap:,}")
