"""Minimales RAG über KI-DOCS-PUBLIC (nur numpy nötig).
  python rag_beispiel.py "Wie begrenze ich Kosten?" --tool mistral        (braucht MISTRAL_API_KEY für die Frage)
  python rag_beispiel.py --aehnlich claude-api:12345                       (ohne Schlüssel: ähnliche Stücke zu einem bekannten)
  python rag_beispiel.py "rate limits" --stichwort                         (ohne Schlüssel)"""
import argparse, json, os, pathlib, re, urllib.request
import numpy as np

hier = pathlib.Path(__file__).parent
man = json.loads((hier / "manifest.json").read_text(encoding="utf-8"))
zeilen = [json.loads(l) for l in (hier / man["zeilen_datei"]).read_text(encoding="utf-8").splitlines()]
vek = np.fromfile(hier / man["vektor_datei"], np.float16).reshape(-1, man["dimension"]).astype(np.float32)
assert len(zeilen) == len(vek)

p = argparse.ArgumentParser()
p.add_argument("frage", nargs="?", default="")
p.add_argument("--tool"); p.add_argument("--art"); p.add_argument("--k", type=int, default=5)
p.add_argument("--stichwort", action="store_true"); p.add_argument("--aehnlich")
a = p.parse_args()
maske = np.array([(not a.tool or z["tool"] == a.tool) and (not a.art or z["art"].lower() == a.art.lower()) for z in zeilen])

if a.aehnlich:
    q = vek[[z["id"] for z in zeilen].index(a.aehnlich)]
    punkte = vek @ q
elif a.stichwort or not os.environ.get("MISTRAL_API_KEY"):
    w = re.findall(r"\w{2,}", a.frage.lower())
    punkte = np.array([sum(z["text"].lower().count(k) + 5 * (k in z["titel"].lower()) for k in w) for z in zeilen], dtype=np.float32)
else:
    r = urllib.request.Request("https://api.mistral.ai/v1/embeddings", data=json.dumps({"model": man["embedding_modell"], "input": [a.frage]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["MISTRAL_API_KEY"]})
    q = np.array(json.load(urllib.request.urlopen(r, timeout=60))["data"][0]["embedding"], np.float32)
    punkte = vek @ (q / np.linalg.norm(q))
punkte[~maske] = -1e9
for i in np.argsort(-punkte)[: a.k]:
    z = zeilen[i]
    print(f"[{z['id']}] {z['tool']} · {z['art']} · {z['titel']}\n  {z['url'] or z['quelle']}\n  {z['text'][:300].strip()}\n")
