"""Fetch only explicitly reviewed URLs; extract, clean, deduplicate and chunk text."""
from __future__ import annotations
import hashlib, re
from datetime import date
from pathlib import Path
import requests

def extract_pages(source: dict) -> list[tuple[int | None,str]]:
    response=requests.get(source["source_url"],timeout=25,headers={"User-Agent":"OrbitIQ educational research project"})
    response.raise_for_status()
    content_type=response.headers.get("content-type","").lower()
    if "pdf" in content_type or source["source_url"].lower().endswith(".pdf"):
        import fitz
        doc=fitz.open(stream=response.content,filetype="pdf")
        return [(index+1,page.get_text("text")) for index,page in enumerate(doc)]
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(response.text,"html.parser")
    for node in soup(["script","style","nav","footer","header","noscript","figure","figcaption","picture","img","video","audio","iframe","form"]): node.decompose()
    for node in soup.select('[class*="breadcrumb"], [class*="caption"], [class*="pagination"], [class*="social-share"], [class*="related-content"]'):
        node.decompose()
    main=soup.find("main") or soup.find("article") or soup.body or soup
    return [(None,main.get_text("\n",strip=True))]

def extract(source: dict) -> str:
    return "\n".join(text for _,text in extract_pages(source))

def clean(text: str) -> str:
    text=text.replace("\xa0"," ")
    lines=[re.sub(r"\s+"," ",line).strip() for line in text.splitlines()]
    boilerplate={"skip to main content","menu","share","related","more","image","video","audio"}
    return "\n".join(line for line in lines if len(line)>30 and line.casefold() not in boilerplate and not line.casefold().startswith(("skip to content","share this page","related articles","related content")))

def chunk_text(text: str, max_chars: int=1800, overlap: int=220) -> list[str]:
    paragraphs=[p.strip() for p in re.split(r"\n+",text) if p.strip()]
    text="\n\n".join(paragraphs)
    chunks=[]; start=0
    while start < len(text):
        hard_end=min(start+max_chars,len(text))
        end=hard_end
        if hard_end < len(text):
            # Prefer a sentence or word boundary near the limit without allowing oversized rows.
            floor=start+int(max_chars*0.72)
            boundary=max(text.rfind(mark,floor,hard_end) for mark in (". ","? ","! ","\n"," "))
            if boundary > floor:
                end=boundary+(1 if text[boundary] in ".?!" else 0)
        piece=text[start:end].strip()
        if piece: chunks.append(piece)
        if end >= len(text): break
        start=max(start+1,end-overlap)
    return chunks

def ingest(manifest: list[dict], out: Path) -> list[dict]:
    out.mkdir(parents=True,exist_ok=True); seen=set(); rows=[]
    source_ids=set()
    for source in manifest:
        if not source.get("allow_ingest",False): continue
        required=("document_id","title","category","publisher","source_url","license")
        missing=[key for key in required if not source.get(key)]
        if missing: raise ValueError(f"Approved source missing metadata: {', '.join(missing)}")
        if source["document_id"] in source_ids: raise ValueError(f"Duplicate approved document_id: {source['document_id']}")
        if not source["source_url"].startswith("https://"): raise ValueError("Only HTTPS sources can be ingested")
        source_ids.add(source["document_id"])
        number=0
        for page_number,raw_text in extract_pages(source):
            for text in chunk_text(clean(raw_text)):
                digest=hashlib.sha256((source["source_url"]+"\0"+" ".join(text.casefold().split())).encode()).hexdigest()
                if digest in seen: continue
                seen.add(digest); number+=1
                rows.append({"chunk_id":f"{source['document_id']}-{number:03d}","document_id":source["document_id"],"chunk_text":text,"title":source["title"],"category":source["category"],"subject_domain":source.get("subject_domain",source["category"]),"coverage_domain":source.get("coverage_domain",source["category"]),"publisher":source["publisher"],"source_url":source["source_url"],"page_number":page_number,"retrieval_date":date.today().isoformat(),"publication_date":source.get("publication_date"),"license":source["license"],"source_approved":True})
    return rows
