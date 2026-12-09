#!/usr/bin/env python3
"""Locally fine-tune MiniLM under human-approved or explicitly AI-assisted protocol."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

# Training is offline and never initializes an LLM provider, regardless of .env.
os.environ['ORBITIQ_LLM_PROVIDER'] = 'none'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
DATA=ROOT/'backend/data'
EXPERIMENT=DATA/'training/phase8-v3'


def check_quality_gate():
    from app.evaluation.dataset_reviews import training_review_payload, gate_summary
    payload=training_review_payload(DATA)
    gates=gate_summary(DATA)['exploratory_training']
    return payload['manifest'], list(gates['blockers'])


def check_release_gate():
    from app.evaluation.dataset_reviews import gate_summary
    return gate_summary(DATA)['final_release_evaluation']


def weight_fingerprint(model):
    digest=hashlib.sha256()
    for name,param in sorted(model.named_parameters(),key=lambda row:row[0]):
        digest.update(name.encode());digest.update(str(tuple(param.shape)).encode())
        digest.update(param.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--preflight',action='store_true',help='Check exploratory training requirements without loading weights.')
    parser.add_argument('--release-preflight',action='store_true',help='Check independent held-out review requirements, without training.')
    parser.add_argument('--ai-assisted-exploratory',action='store_true',help='Use the checksum-verified AI-assisted exploratory dataset; does not imply human approval.')
    parser.add_argument('--device',choices=('auto','cpu','mps'),default='auto')
    parser.add_argument('--epochs',type=int,default=3)
    parser.add_argument('--batch-size',type=int,default=4)
    parser.add_argument('--learning-rate',type=float,default=2e-5)
    args=parser.parse_args()
    if args.release_preflight:
        print(json.dumps({'training_performed':False,**check_release_gate()},indent=2));return 0
    if args.ai_assisted_exploratory:
        ai_dir=EXPERIMENT.parent/(EXPERIMENT.name+'-ai-assisted')
        ai_manifest_path=ai_dir/'manifest.json'
        ai_manifest=json.loads(ai_manifest_path.read_text())
        ai_rows_path=ai_dir/'exploratory_training_rows.jsonl'
        ai_raw=ai_rows_path.read_bytes()
        ai_rows=[json.loads(x) for x in ai_raw.decode().splitlines() if x.strip()]
        ai_errors=[]
        if hashlib.sha256(ai_raw).hexdigest()!=ai_manifest.get('eligible_training_jsonl_sha256'): ai_errors.append('AI-assisted eligible dataset checksum mismatch')
        if len(ai_rows)!=ai_manifest.get('ai_recommended_exploratory_eligible'): ai_errors.append('AI-assisted row count differs from manifest')
        if ai_manifest.get('source_dataset_sha256')!=json.loads((EXPERIMENT/'training_manifest.json').read_text())['candidate_jsonl_sha256']: ai_errors.append('AI-assisted source dataset checksum is stale')
        from app.evaluation.dataset_protocol import validate_training_dataset
        ai_errors.extend(validate_training_dataset(DATA))
        base_path=EXPERIMENT/'training_candidates.jsonl'
        base_rows={r['record_id']:r for r in (json.loads(line) for line in base_path.read_text().splitlines() if line.strip())}
        corpus_by_id={c['chunk_id']:c for c in __import__('app.services.knowledge',fromlist=['load_chunks']).load_chunks(DATA)}
        reserved=set(json.loads((DATA/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())['source_documents_excluded_from_training'])
        source_groups={}
        for row in ai_rows:
            if row.get('ai_assisted_review',{}).get('exploratory_eligible') is not True or row.get('ai_assisted_review',{}).get('human_approval') is not False: ai_errors.append(f"{row.get('record_id')}: missing eligible AI-only review provenance")
            base=base_rows.get(row.get('record_id'))
            if not base or any(row.get(k)!=base.get(k) for k in ('query','split','positive_document_id','positive_chunk_id','positive_passage','positive_source_chunk_ids','negative_candidates')): ai_errors.append(f"{row.get('record_id')}: AI dataset content differs from checksum-verified source dataset")
            docs=[row.get('positive_document_id'),*[n.get('document_id') for n in row.get('negative_candidates',[])]]
            for doc in docs:
                if doc in reserved: ai_errors.append(f"{row.get('record_id')}: reserved held-out source entered AI loss data")
                if doc in source_groups and source_groups[doc]!=row.get('split'): ai_errors.append(f"{row.get('record_id')}: source group crosses train/validation in AI loss data: {doc}")
                source_groups[doc]=row.get('split')
            for cid in row.get('positive_source_chunk_ids') or [row.get('positive_chunk_id')]:
                if not corpus_by_id.get(cid) or corpus_by_id[cid]['document_id']!=row.get('positive_document_id'): ai_errors.append(f"{row.get('record_id')}: positive source chunk metadata mismatch")
            for negative in row.get('negative_candidates',[]):
                chunk=corpus_by_id.get(negative.get('chunk_id'))
                if not chunk or chunk.get('document_id')!=negative.get('document_id') or chunk.get('chunk_text')!=negative.get('passage'): ai_errors.append(f"{row.get('record_id')}: negative passage metadata mismatch")
        counts={s:sum(r['split']==s for r in ai_rows) for s in ('train','validation')}
        if source_groups!=ai_manifest.get('source_group_assignments'): ai_errors.append('AI eligible source-group manifest mismatch')
        if counts['train']<20 or counts['validation']<5: ai_errors.append(f'AI exploratory minimum not met: {counts}')
        if ai_errors: raise SystemExit('AI-assisted exploratory quality gate blocked: '+'; '.join(ai_errors[:8]))
        manifest={**ai_manifest,'candidate_count':len(ai_rows),'dataset_id':ai_manifest['dataset_id'],'candidate_jsonl_sha256':ai_manifest['eligible_training_jsonl_sha256']}
        latest={}
        source_rows=ai_rows
    else:
        manifest,blockers=check_quality_gate()
        if blockers:
            print(json.dumps({'status':'blocked_exploratory_training_gate','training_performed':False,'dataset_id':manifest['dataset_id'],'candidate_count':manifest['candidate_count'],'blockers':blockers},indent=2));return 0
        _,source_rows,latest=__import__('app.evaluation.dataset_reviews',fromlist=['load_training_bundle']).load_training_bundle(DATA)
    if not args.ai_assisted_exploratory and blockers:
        print(json.dumps({'status':'blocked_exploratory_training_gate','training_performed':False,'dataset_id':manifest['dataset_id'],'candidate_count':manifest['candidate_count'],'blockers':blockers},indent=2));return 0
    if args.preflight:
        print(json.dumps({'status':'exploratory_training_gate_passed_preflight_only','training_performed':False},indent=2));return 0
    if args.epochs<1 or args.epochs>10 or args.batch_size<1 or args.batch_size>16 or args.learning_rate<=0:
        raise SystemExit('Use 1-10 epochs, batch size 1-16, and a positive learning rate.')

    import numpy as np
    import psutil
    import torch
    from sentence_transformers import SentenceTransformer
    from app.core.config import get_settings
    from app.services.knowledge import load_chunks
    from app.evaluation.dataset_protocol import validate_training_dataset
    from app.training import cosine_triplet_margin_loss
    from app.retrieval.metrics import metric_values

    settings=get_settings()
    protocol_errors=validate_training_dataset(DATA)
    if protocol_errors: raise SystemExit('Dataset split protocol validation failed; training stopped: '+'; '.join(protocol_errors[:5]))
    if args.device=='mps' and not torch.backends.mps.is_available(): raise SystemExit('MPS was requested but is unavailable; choose --device cpu.')
    device='mps' if args.device=='mps' or (args.device=='auto' and torch.backends.mps.is_available()) else 'cpu'
    random.seed(42);np.random.seed(42);torch.manual_seed(42)
    if device=='mps':torch.mps.manual_seed(42)
    candidate_rows=source_rows
    candidates={row['record_id']:row for row in candidate_rows}
    if args.ai_assisted_exploratory:
        train_rows=[(row,row['ai_assisted_review']) for row in candidate_rows if row['split']=='train' and row['ai_assisted_review']['exploratory_eligible']]
        validation=[(row,row['ai_assisted_review']) for row in candidate_rows if row['split']=='validation' and row['ai_assisted_review']['exploratory_eligible']]
    else:
        approved=[(candidates[record_id],review) for record_id,review in latest.items() if review.get('review_status')=='approved' and record_id in candidates]
        train_rows=[(row,review) for row,review in approved if row['split']=='train']
        validation=[(row,review) for row,review in approved if row['split']=='validation']
    if len(train_rows)<20 or len(validation)<5: raise SystemExit('Approved or AI-screened records fell below the exploratory gate; no training performed.')
    model=SentenceTransformer(settings.embedding_model,revision=settings.embedding_revision,device=device,local_files_only=True)
    model.max_seq_length=min(128,model.max_seq_length)
    optimizer=torch.optim.AdamW(model.parameters(),lr=args.learning_rate,weight_decay=.01)
    corpus=load_chunks(settings.data_dir);chunk_by_id={row['chunk_id']:row for row in corpus}
    training_examples=[]
    for row,review in train_rows:
        if args.ai_assisted_exploratory:
            verified={item['chunk_id'] for item in review['negative_reviews'] if item['recommendation']=='retain_as_exploratory_negative_candidate'}
        else:
            verified={item['chunk_id'] for item in review['negative_reviews'] if item['is_irrelevant'] is True}
        negatives=[item for item in row['negative_candidates'] if item['chunk_id'] in verified]
        if not negatives: raise SystemExit(f"No human-approved irrelevant negative remains for {row['record_id']}.")
        for negative in negatives:
            in_corpus=chunk_by_id.get(negative['chunk_id'])
            if not in_corpus or in_corpus['chunk_text']!=negative['passage']:
                raise SystemExit(f"Negative passage no longer matches corpus for {row['record_id']}.")
        negative=negatives[0]
        training_examples.append((review.get('corrected_question') or row['query'],review.get('corrected_positive_passage') or row['positive_passage'],negative['passage']))
    validation_queries=[review.get('corrected_question') or row['query'] for row,review in validation]
    validation_docs=[{row['positive_document_id']} for row,review in validation]
    heldout_manifest=json.loads((settings.data_dir/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())
    reserved=set(heldout_manifest['source_documents_excluded_from_training'])
    validation_corpus=[row for row in corpus if row['document_id'] not in reserved]
    output=DATA/'models/phase8-v3-ai-assisted-minilm-triplet-v1';output.mkdir(parents=True,exist_ok=True)
    process=psutil.Process();peak_rss=process.memory_info().rss;started=time.perf_counter()
    initial=weight_fingerprint(model)
    def validation_metrics():
        qv=model.encode(validation_queries,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
        cv=model.encode([row['chunk_text'] for row in validation_corpus],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)
        docs=[row['document_id'] for row in validation_corpus]
        result={}
        for k in (1,3,5):
            values=[metric_values(list(dict.fromkeys(docs[index] for index in np.argsort(np.asarray(cv)@vector)[::-1])),relevant,k) for vector,relevant in zip(qv,validation_docs)]
            for metric in ('hit','precision','recall','mrr','ndcg'):
                result[f'{metric}@{k}']=float(np.mean([v[metric] for v in values]))
        return result
    model.eval();baseline_validation=validation_metrics()
    steps_per_epoch=(len(training_examples)+args.batch_size-1)//args.batch_size
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,T_max=max(1,args.epochs*steps_per_epoch))
    curves=[];best_state=None;best_mrr=-1.;stale=0;step_count=0
    for epoch in range(1,args.epochs+1):
        model.train();random.shuffle(training_examples);losses=[]
        for start in range(0,len(training_examples),args.batch_size):
            batch=training_examples[start:start+args.batch_size]
            anchors,positives,negatives=([item[i] for item in batch] for i in range(3))
            features=[{key:value.to(device) for key,value in model.preprocess(texts).items() if hasattr(value,'to')} for texts in (anchors,positives,negatives)]
            embeddings=[model(feature)['sentence_embedding'] for feature in features]
            loss=cosine_triplet_margin_loss(*embeddings,margin=.2)
            optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);optimizer.step();scheduler.step();step_count+=1
            losses.append(float(loss.detach().cpu()));peak_rss=max(peak_rss,process.memory_info().rss)
        model.eval();metrics=validation_metrics();curves.append({'epoch':epoch,'training_loss':float(np.mean(losses)),'validation':metrics,'learning_rate':scheduler.get_last_lr()[0],'optimizer_steps':step_count})
        if metrics['mrr@5']>best_mrr:
            best_mrr=metrics['mrr@5'];best_state={name:t.detach().cpu().clone() for name,t in model.state_dict().items()};stale=0
        else:
            stale+=1
            if stale>=2:break
    if best_state:model.load_state_dict(best_state)
    model.save(str(output));final=weight_fingerprint(model)
    if initial==final:raise RuntimeError('Fine-tuning completed without weight changes; checkpoint rejected.')
    run={'status':'ai_assisted_exploratory_candidate_requires_human_review_and_independent_final_evaluation' if args.ai_assisted_exploratory else 'exploratory_candidate_requires_independent_final_evaluation','training_performed':True,'checkpoint_available':True,'provider_calls':0,'review_protocol':'AI-assisted local embedding screen; not human approved' if args.ai_assisted_exploratory else 'human approved','dataset_id':manifest['dataset_id'],'dataset_sha256':manifest['candidate_jsonl_sha256'],'base_model':settings.embedding_model,'base_revision':settings.embedding_revision,'loss':'cosine triplet margin loss','margin':.2,'seed':42,'device':device,'epochs_requested':args.epochs,'epochs_completed':len(curves),'batch_size':args.batch_size,'learning_rate':args.learning_rate,'max_sequence_length':model.max_seq_length,'train_records_used':len(train_rows),'validation_records_used':len(validation),'ai_screened_train_records':len(train_rows) if args.ai_assisted_exploratory else 0,'ai_screened_validation_records':len(validation) if args.ai_assisted_exploratory else 0,'human_approved_train_records':0 if args.ai_assisted_exploratory else len(train_rows),'human_approved_validation_records':0 if args.ai_assisted_exploratory else len(validation),'training_triplets':len(training_examples),'initial_weight_sha256':initial,'final_weight_sha256':final,'weights_changed':True,'baseline_validation':baseline_validation,'best_candidate_validation':curves[-1]['validation'],'best_validation_mrr':best_mrr,'training_curves':curves,'duration_seconds':round(time.perf_counter()-started,2),'peak_process_rss_bytes':peak_rss,'checkpoint_path':str(output.relative_to(ROOT)),'independent_heldout_evaluated':False,'selection_note':'Checkpoint selection uses only non-heldout, source-group-isolated training and validation records. The independent held-out data is not loaded for optimizer updates or selection.'}
    artifact_dir=DATA/'evaluation'/'phase8-ai-assisted-training-v1';artifact_dir.mkdir(parents=True,exist_ok=True)
    import platform,torch,sentence_transformers
    run.update({'model_parameter_count':sum(p.numel() for p in model.parameters()),'checkpoint_size_bytes':sum(p.stat().st_size for p in output.rglob('*') if p.is_file()),'torch_version':torch.__version__,'sentence_transformers_version':sentence_transformers.__version__,'python_version':platform.python_version(),'platform':platform.platform(),'model_selection_metric':'validation MRR@5','training_data_protocol':'AI-assisted exploratory only; human release gate remains pending'})
    (artifact_dir/'training_curves.json').write_text(json.dumps(curves,indent=2)+'\n',encoding='utf-8')
    (artifact_dir/'training_run.json').write_text(json.dumps(run,indent=2)+'\n',encoding='utf-8')
    try:
        import matplotlib.pyplot as plt
        fig,ax=plt.subplots(figsize=(7,4));ax.plot(range(1,len(curves)+1),[x['training_loss'] for x in curves],marker='o',label='Training loss');ax.set(xlabel='Epoch',ylabel='Cosine triplet margin loss',title='OrbitIQ AI-assisted exploratory fine-tuning');ax.grid(True,alpha=.25);ax.legend();fig.tight_layout();fig.savefig(artifact_dir/'training_loss.png',dpi=160);plt.close(fig)
    except ImportError:run['training_loss_plot_status']='matplotlib unavailable; epoch losses retained in training_curves.json'
    (artifact_dir/'training_run.json').write_text(json.dumps(run,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:run[k] for k in ('status','training_performed','device','epochs_completed','train_records_used','validation_records_used','weights_changed','baseline_validation','best_candidate_validation','duration_seconds','peak_process_rss_bytes')},indent=2))
    return 0

if __name__=='__main__':raise SystemExit(main())
