"""Offline, non-human screening helpers for Phase 8 review-pending data."""
from __future__ import annotations
import re
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.core.config import get_settings
from sentence_transformers import SentenceTransformer

STOP={'a','an','and','are','as','at','be','been','being','by','can','could','did','do','does','for','from','how','in','into','is','it','of','on','or','that','the','their','them','there','these','this','to','was','were','what','when','where','which','who','why','will','with'}
def tokens(text:str)->set[str]:
    return {x for x in re.findall(r'[a-z0-9]+',text.casefold()) if len(x)>1 and x not in STOP}
def lexical_coverage(reference:str, passage:str)->float:
    wanted=tokens(reference)
    return len(wanted & tokens(passage))/max(1,len(wanted))
def load_encoder():
    settings=get_settings()
    return SentenceTransformer(settings.embedding_model,revision=settings.embedding_revision,local_files_only=True),settings.embedding_model,settings.embedding_revision
def encode(model,texts):
    safe=[x if isinstance(x,str) and x.strip() else ' ' for x in texts]
    return model.encode(safe,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False,batch_size=64)
def cos(a,b):return float(np.dot(a,b))
def positive_score(q_sim,answer_sim,coverage):
    if answer_sim is None:return .78*q_sim+.22*coverage
    return .38*q_sim+.47*answer_sim+.15*coverage
def negative_risk(q_sim,answer_sim,coverage):
    return max(q_sim,answer_sim if answer_sim is not None else q_sim,coverage*.72)
def near_duplicate(a,b):
    from difflib import SequenceMatcher
    if SequenceMatcher(None,a.casefold(),b.casefold()).ratio()>=.82:return True
    x,y=list(tokens(a)),list(tokens(b));sx=set(zip(x,x[1:],x[2:],x[3:]));sy=set(zip(y,y[1:],y[2:],y[3:]));return bool(sx and sy and len(sx&sy)/len(sx|sy)>=.45)
def write_json(path:Path,value):
    import json
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
