"""Resume the four remaining Groq smoke questions through the running local API."""
import json,os,sys,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ARTIFACT=ROOT/'backend/data/evaluation/groq_live_smoke.json'
API=os.environ.get('ORBITIQ_API_URL','http://127.0.0.1:8000').rstrip('/')+'/api/ask'
QUESTIONS=[
 'How does atmospheric drag affect satellites?',
 'How do Earth observation satellites monitor climate change?',
 'What is the difference between periapsis and apoapsis?',
 'Why do satellites use different orbital inclinations?',
]

def persist(data):
 tmp=ARTIFACT.with_suffix('.tmp')
 tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
 tmp.replace(ARTIFACT)

def seconds(value):
 try:
  value=str(value).strip().lower()
  return float(value[:-2])/1000 if value.endswith('ms') else float(value[:-1])*60 if value.endswith('m') else float(value[:-1]) if value.endswith('s') else float(value)
 except (TypeError,ValueError): return 0.0

def delay_for(quota,usage):
 quota=quota or {};usage=usage or {}
 try: limit=int(quota.get('x-ratelimit-limit-tokens',0))
 except (TypeError,ValueError): limit=0
 tokens=usage.get('total_tokens') or ((usage.get('input_tokens') or 0)+(usage.get('output_tokens') or 0))
 delay=max(20.0,60*float(tokens)/(limit*0.70)) if limit and tokens else 20.0
 try: remaining=int(quota.get('x-ratelimit-remaining-tokens',-1))
 except (TypeError,ValueError): remaining=-1
 if tokens and remaining>=0 and remaining<tokens*1.25:
  delay=max(delay,seconds(quota.get('x-ratelimit-reset-tokens'))+1)
 return min(delay,3600)

def main():
 data=json.loads(ARTIFACT.read_text())
 rows=data.setdefault('answerable_smoke_questions',[])
 completed={r.get('question') for r in rows if r.get('http_status')==200 and r.get('provider')=='groq'}
 for index,question in enumerate(QUESTIONS):
  if question in completed: continue
  payload=json.dumps({'question':question,'mode':'standard'}).encode()
  req=urllib.request.Request(API,data=payload,headers={'Content-Type':'application/json'},method='POST')
  start=time.perf_counter();status=None;body={};error=None
  try:
   with urllib.request.urlopen(req,timeout=120) as response:
    status=response.status;body=json.loads(response.read())
  except urllib.error.HTTPError as exc:
   status=exc.code
   try: error=json.loads(exc.read().decode(errors='replace')).get('detail','Provider/API request failed')
   except Exception: error='Provider/API request failed'
  except Exception as exc:
   error=f'Backend request failed: {type(exc).__name__}'
  row={'question':question,'http_status':status,'request_wall_latency_ms':round((time.perf_counter()-start)*1000,2),'provider':body.get('provider'),'model':body.get('model'),'answer':body.get('answer'),'abstained':body.get('abstained'),'sources':[{'chunk_id':s.get('chunk_id'),'document_id':s.get('document_id'),'title':s.get('title'),'publisher':s.get('publisher'),'source_url':s.get('source_url'),'page_number':s.get('page_number'),'retrieved_at':s.get('retrieved_at'),'chunk_text':s.get('chunk_text')} for s in body.get('sources',[])],'citation_validation':body.get('citation_validation'),'usage':body.get('usage'),'latency_ms':body.get('latency_ms'),'quota':body.get('quota'),'retry_attempts':body.get('retry_attempts',0),'error':error}
  previous_index=next((i for i,old in enumerate(rows) if old.get('question')==question),None)
  if previous_index is None: rows.append(row)
  else: rows[previous_index]=row
  persist(data)
  print(json.dumps({'question':question,'http_status':status,'provider':row['provider'],'model':row['model'],'input_tokens':(row.get('usage') or {}).get('input_tokens'),'output_tokens':(row.get('usage') or {}).get('output_tokens'),'latency_ms':row.get('latency_ms'),'quota':row.get('quota'),'error':error}),flush=True)
  if status!=200 or row['provider']!='groq':
   data['smoke_stop_reason']='A smoke request did not return a Groq HTTP 200 response.';persist(data);break
  quota=row.get('quota') or {}
  try:
   if int(quota.get('x-ratelimit-remaining-requests',1))<=0:
    data['smoke_stop_reason']='Groq reported no remaining requests.';persist(data);break
  except (TypeError,ValueError): pass
  pending=[q for q in QUESTIONS if q not in {r.get('question') for r in rows if r.get('http_status')==200 and r.get('provider')=='groq'}]
  if pending:
   pause=delay_for(quota,row.get('usage'));print(json.dumps({'pacing_wait_seconds':round(pause,2)}),flush=True);time.sleep(pause)
 completed={r.get('question') for r in rows if r.get('http_status')==200 and r.get('provider')=='groq'}
 data['remaining_smoke_questions']=[q for q in QUESTIONS if q not in completed]
 data['smoke_questions_completed']=2+len(completed)
 data['smoke_provider_generation_requests']=2+sum(1+(r.get('retry_attempts') or 0) for r in rows if r.get('http_status')==200 and r.get('provider')=='groq')
 persist(data)
 print(json.dumps({'remaining_smoke_questions':data['remaining_smoke_questions'],'smoke_questions_completed':data['smoke_questions_completed'],'smoke_provider_generation_requests':data['smoke_provider_generation_requests']}))

if __name__=='__main__':main()
