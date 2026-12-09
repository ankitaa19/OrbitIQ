#!/usr/bin/env python3
"""Pretrained/fine-tuned retrieval comparison; selection is frozen before held-out access."""
import json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from sentence_transformers import SentenceTransformer
from app.services.knowledge import load_chunks
from app.retrieval.metrics import metric_values
DATA=ROOT/'backend/data';OUT=DATA/'evaluation/phase8-ai-assisted-training-v1'
def evaluate(label,model,rows,chunks):
 t=time.perf_counter();cv=model.encode([x['chunk_text'] for x in chunks],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False,batch_size=16);corpus_ms=(time.perf_counter()-t)*1000
 docs=[x['document_id'] for x in chunks];detail=[];embed_ms=[];retr_ms=[]
 for row in rows:
  t=time.perf_counter();q=model.encode([row['question']],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)[0];embed_ms.append((time.perf_counter()-t)*1000)
  t=time.perf_counter();scores=np.asarray(cv)@q;order=np.argsort(scores)[::-1];retr_ms.append((time.perf_counter()-t)*1000)
  ranked=list(dict.fromkeys(docs[i] for i in order));relevant=set(row['source_document_ids']);metrics={}
  for k in (1,3,5):
   m=metric_values(ranked,relevant,k)
   for name,val in m.items():metrics[f'{name}@{k}']=val
  detail.append({'record_id':row['record_id'],'question':row['question'],'relevant_source_documents':sorted(relevant),'top5_document_ids':ranked[:5],'top5_chunk_ids':[chunks[i]['chunk_id'] for i in order[:5]],'metrics':metrics,'query_embedding_ms':round(embed_ms[-1],3),'similarity_search_ms':round(retr_ms[-1],3)})
 aggregate={key:float(np.mean([r['metrics'][key] for r in detail])) for key in detail[0]['metrics']}
 return {'model':label,'parameter_count':sum(p.numel() for p in model.parameters()),'parameter_bytes_fp32_estimate':sum(p.numel() for p in model.parameters())*4,'corpus_embedding_ms':round(corpus_ms,3),'mean_query_embedding_ms':round(float(np.mean(embed_ms)),3),'median_query_embedding_ms':round(float(np.median(embed_ms)),3),'mean_similarity_search_ms':round(float(np.mean(retr_ms)),3),'median_similarity_search_ms':round(float(np.median(retr_ms)),3),'aggregate':aggregate,'per_query':detail}
def main():
 decision=json.loads((OUT/'model_selection_decision.json').read_text());assert decision['selection_frozen_before_heldout_evaluation'] is True
 cases=[json.loads(x) for x in (DATA/'evaluation/phase8-independent-v2/evaluation_candidates.jsonl').read_text().splitlines() if x.strip()];retr=[x for x in cases if x['answerable']];chunks=load_chunks(DATA)
 from app.core.config import get_settings
 s=get_settings();base=SentenceTransformer(s.embedding_model,revision=s.embedding_revision,device='cpu',local_files_only=True)
 tuned=SentenceTransformer(str(DATA/'models/phase8-v3-ai-assisted-minilm-triplet-v1'),device='cpu',local_files_only=True)
 results={'protocol':'Held-out cases accessed only after model-selection decision was written. AI-assisted source-document judgments; not human relevance labels.','heldout_answerable_cases':len(retr),'heldout_abstention_cases':len(cases)-len(retr),'total_heldout_cases':len(cases),'pretrained':evaluate('pretrained MiniLM',base,retr,chunks),'fine_tuned':evaluate('AI-assisted exploratory fine-tuned MiniLM',tuned,retr,chunks),'human_review':'pending','model_selection_decision':decision['decision']}
 (OUT/'heldout_retrieval_comparison.json').write_text(json.dumps(results,indent=2)+'\n');print(json.dumps({k:{'aggregate':v['aggregate'],'mean_query_embedding_ms':v['mean_query_embedding_ms'],'mean_similarity_search_ms':v['mean_similarity_search_ms']} for k,v in [('pretrained',results['pretrained']),('fine_tuned',results['fine_tuned'])]},indent=2))
if __name__=='__main__':main()
