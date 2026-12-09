import json
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_runtime_architecture_endpoint_reports_loaded_pretrained_model():
    response = client.get('/api/model/architecture')
    assert response.status_code == 200
    data = response.json()
    assert data['available'] is True
    assert data['status'] == 'pretrained_inference'
    assert data['sentence_embedding_dimension'] == 384
    assert data['encoder_layers'] == 6
    assert data['pooling']['mode'] == 'mean' and data['pooling']['mean_tokens'] is True
    assert data['total_parameters'] > 20_000_000
    assert len(data['weight_sha256']) == 64


def test_training_status_loads_phase8_candidate_manifest_and_reports_ai_assisted_training():
    response = client.get('/api/training/status')
    assert response.status_code == 200
    data = response.json()
    assert data['training_performed'] is True
    assert data['review_protocol']=='AI-assisted local embedding screen; not human approved'
    assert data['checkpoint_available'] is True
    assert data['manifest']['dataset_id'] == 'orbitiq-phase8-training-v3'
    assert data['manifest']['candidate_count'] == 116
    assert data['counts']['train'] == 101 and data['counts']['validation'] == 15
    assert data['counts']['excluded'] == 43
    assert data['counts']['hard_negative_candidates'] == 232
    assert data['counts']['pending'] == 115 and data['counts']['approved'] == 1
    assert data['counts']['hard_negatives_pending'] == 230
    assert data['quality_gates']['exploratory_training']['ready'] is False
    assert data['quality_gates']['final_release_evaluation']['ready'] is False


def test_training_and_independent_heldout_review_payloads_report_real_pending_counts():
    training=client.get('/api/training/review')
    heldout=client.get('/api/evaluation/heldout-review')
    assert training.status_code==heldout.status_code==200
    train=training.json(); test=heldout.json()
    assert len(train['records'])==116 and sum(row['review_status']=='approved' for row in train['records'])==1 and sum(row['review_status']=='pending' for row in train['records'])==115
    assert len(test['records'])==50 and all(row['review_status']=='pending' for row in test['records'])
    assert test['counts']['retrieval_ranking']==35 and test['counts']['abstention']==15


def test_training_protocol_rejects_reserved_heldout_source_leakage_in_negative_passage(tmp_path):
    from app.evaluation.dataset_protocol import validate_training_dataset
    source=Path(__file__).resolve().parents[1]/'data'
    for relative in ('training/phase8-v3','evaluation/phase8-independent-v2'):
        shutil.copytree(source/relative,tmp_path/relative)
    path=tmp_path/'training/phase8-v3/training_candidates.jsonl';rows=[json.loads(x) for x in path.read_text().splitlines()]
    from app.services.knowledge import load_chunks
    chunks=load_chunks(source);held=json.loads((tmp_path/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())['source_documents_excluded_from_training'];chunk=next(c for c in chunks if c['document_id'] in held)
    rows[0]['negative_candidates'][0].update({'chunk_id':chunk['chunk_id'],'document_id':chunk['document_id'],'passage':chunk['chunk_text'],'source_url':chunk['source_url'],'source_group':chunk['document_id']})
    payload=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(rows,key=lambda x:x['record_id']));path.write_text(payload)
    manifest_path=tmp_path/'training/phase8-v3/training_manifest.json';manifest=json.loads(manifest_path.read_text());import hashlib;manifest['candidate_jsonl_sha256']=hashlib.sha256(payload.encode()).hexdigest();manifest_path.write_text(json.dumps(manifest))
    errors=validate_training_dataset(tmp_path)
    assert any('reserved held-out source in negative passage' in x for x in errors)
    from app.evaluation.dataset_reviews import gate_summary
    gates=gate_summary(tmp_path)['exploratory_training']
    assert gates['ready'] is False and any('split protocol validation failed' in x for x in gates['blockers'])


def test_training_protocol_rejects_source_group_crossing_via_negative(tmp_path):
    from app.evaluation.dataset_protocol import validate_training_dataset
    source=Path(__file__).resolve().parents[1]/'data'
    for relative in ('training/phase8-v3','evaluation/phase8-independent-v2'):
        shutil.copytree(source/relative,tmp_path/relative)
    path=tmp_path/'training/phase8-v3/training_candidates.jsonl';rows=[json.loads(x) for x in path.read_text().splitlines()]
    from app.services.knowledge import load_chunks
    chunks=load_chunks(source);validation_docs={r['positive_document_id'] for r in rows if r['split']=='validation'};chunk=next(c for c in chunks if c['document_id'] in validation_docs)
    train=next(r for r in rows if r['split']=='train');train['negative_candidates'][0].update({'chunk_id':chunk['chunk_id'],'document_id':chunk['document_id'],'passage':chunk['chunk_text'],'source_url':chunk['source_url'],'source_group':chunk['document_id']})
    path.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(rows,key=lambda x:x['record_id'])))
    errors=validate_training_dataset(tmp_path)
    assert any('crosses train/validation via negative passage' in x for x in errors)


def test_new_training_and_heldout_manifests_are_valid_and_reviews_pending():
    from app.evaluation.dataset_protocol import validate_training_dataset
    data=Path(__file__).resolve().parents[1]/'data'
    assert validate_training_dataset(data)==[]
    held=json.loads((data/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())
    rows=[json.loads(x) for x in (data/'evaluation/phase8-independent-v2/evaluation_candidates.jsonl').read_text().splitlines()]
    assert held['candidate_count']==50 and 'All 50 cases' in held['quality_gate_blockers'][0]
    assert all(r['review_status']=='pending' and all(p.get('relevant') is None for p in r['candidate_passages']) for r in rows)
    train=[json.loads(x) for x in (data/'training/phase8-v3/training_candidates.jsonl').read_text().splitlines()]
    ear={r['record_id']:r for r in train}
    assert 'nasa-earth-remote-sensing-002' in ear['development_query:ear-01:nasa-earth-remote-sensing']['positive_source_chunk_ids']
    assert set(ear['development_query:ear-02:nasa-earth-remote-sensing']['positive_source_chunk_ids'])=={'nasa-earth-remote-sensing-010','nasa-earth-remote-sensing-011'}

def test_training_protocol_rejects_reserved_heldout_source_leakage_in_negative_passage(tmp_path):
    from app.evaluation.dataset_protocol import validate_training_dataset
    source=Path(__file__).resolve().parents[1]/'data'
    for relative in ('training/phase8-v3','evaluation/phase8-independent-v2'):
        shutil.copytree(source/relative,tmp_path/relative)
    path=tmp_path/'training/phase8-v3/training_candidates.jsonl';rows=[json.loads(x) for x in path.read_text().splitlines()]
    from app.services.knowledge import load_chunks
    chunks=load_chunks(source);held=json.loads((tmp_path/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())['source_documents_excluded_from_training'];chunk=next(c for c in chunks if c['document_id'] in held)
    rows[0]['negative_candidates'][0].update({'chunk_id':chunk['chunk_id'],'document_id':chunk['document_id'],'passage':chunk['chunk_text'],'source_url':chunk['source_url'],'source_group':chunk['document_id']})
    payload=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(rows,key=lambda x:x['record_id']));path.write_text(payload)
    manifest_path=tmp_path/'training/phase8-v3/training_manifest.json';manifest=json.loads(manifest_path.read_text());import hashlib;manifest['candidate_jsonl_sha256']=hashlib.sha256(payload.encode()).hexdigest();manifest_path.write_text(json.dumps(manifest))
    errors=validate_training_dataset(tmp_path)
    assert any('reserved held-out source in negative passage' in x for x in errors)
    from app.evaluation.dataset_reviews import gate_summary
    assert gate_summary(tmp_path)['exploratory_training']['ready'] is False
    assert any('split protocol validation failed' in x for x in gate_summary(tmp_path)['exploratory_training']['blockers'])

def test_training_protocol_rejects_source_group_crossing_via_negative(tmp_path):
    from app.evaluation.dataset_protocol import validate_training_dataset
    source=Path(__file__).resolve().parents[1]/'data'
    for relative in ('training/phase8-v3','evaluation/phase8-independent-v2'):
        shutil.copytree(source/relative,tmp_path/relative)
    path=tmp_path/'training/phase8-v3/training_candidates.jsonl';rows=[json.loads(x) for x in path.read_text().splitlines()]
    from app.services.knowledge import load_chunks
    chunks=load_chunks(source);validation_docs={r['positive_document_id'] for r in rows if r['split']=='validation'};chunk=next(c for c in chunks if c['document_id'] in validation_docs)
    train=next(r for r in rows if r['split']=='train');train['negative_candidates'][0].update({'chunk_id':chunk['chunk_id'],'document_id':chunk['document_id'],'passage':chunk['chunk_text'],'source_url':chunk['source_url'],'source_group':chunk['document_id']})
    path.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(rows,key=lambda x:x['record_id'])))
    errors=validate_training_dataset(tmp_path)
    assert any('crosses train/validation via negative passage' in x for x in errors)

def test_new_training_and_heldout_manifests_are_checksums_valid_and_pending():
    from app.evaluation.dataset_protocol import validate_training_dataset
    data=Path(__file__).resolve().parents[1]/'data'
    assert validate_training_dataset(data)==[]
    held=json.loads((data/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text())
    rows=[json.loads(x) for x in (data/'evaluation/phase8-independent-v2/evaluation_candidates.jsonl').read_text().splitlines()]
    assert held['candidate_count']==50 and 'All 50 cases' in held['quality_gate_blockers'][0]
    assert all(r['review_status']=='pending' and all(p.get('relevant') is None for p in r['candidate_passages']) for r in rows)
    train=[json.loads(x) for x in (data/'training/phase8-v3/training_candidates.jsonl').read_text().splitlines()]
    ear={r['record_id']:r for r in train}
    assert 'nasa-earth-remote-sensing-002' in ear['development_query:ear-01:nasa-earth-remote-sensing']['positive_source_chunk_ids']
    assert set(ear['development_query:ear-02:nasa-earth-remote-sensing']['positive_source_chunk_ids'])=={'nasa-earth-remote-sensing-010','nasa-earth-remote-sensing-011'}


def test_human_review_api_exposes_actual_answers_and_blank_scores():
    response = client.get('/api/evaluation/human-review')
    assert response.status_code == 200
    data = response.json()
    assert len(data['records']) == 22
    assert data['summary']['pending_records'] == 22
    assert data['human_entered_only'] is True
    assert all(record['review_status'] == 'pending' for record in data['records'])
    assert all(not record['reviews'] for record in data['records'])
    assert all(record['answer'] for record in data['records'])


def test_local_human_review_submission_saves_only_reviewer_entered_scores(tmp_path, monkeypatch):
    from app import main
    source = Path(__file__).resolve().parents[1] / 'data' / 'evaluation'
    evaluation = tmp_path / 'evaluation'
    evaluation.mkdir()
    for name in ('phase7_human_review_subset_20.csv', 'phase7_responsible_ai_human_review.csv'):
        shutil.copyfile(source / name, evaluation / name)
    monkeypatch.setattr(main, 'settings', type('Settings', (), {'data_dir': tmp_path})())
    record = main.load_review_records(tmp_path)[0]
    response = TestClient(app).post('/api/evaluation/human-review', json={
        'record_id': record['record_id'], 'reviewer_id': 'reviewer-test',
        'scores': {'factual_correctness': 4, 'relevance': 5},
        'unsupported_claims': 'Check numerical value.', 'comments': 'Partial review.'
    })
    assert response.status_code == 200, response.text
    assert response.json()['saved'] is True
    assert response.json()['review_status'] == 'in_progress'
    saved = (evaluation / 'human_reviews_local.json').read_text()
    assert 'reviewer-test' in saved and 'Check numerical value.' in saved


def test_structured_answer_filters_unknown_ids_and_claim_audit_never_proves_truth():
    from app.rag.output_validation import assess_claim_citations, parse_structured_answer
    import json
    parsed, citations = parse_structured_answer(json.dumps({
        'status': 'answered', 'answer': 'Satellites orbit Earth [orb‑001].',
        'citations': ['orb‑001', 'invented-22'], 'evidence_limitations': [],
        'uncertainty': None, 'abstention_reason': None
    }), {'orb-001'})
    assert parsed.citations == ['orb-001']
    assert citations['invalid_ids'] == ['invented-22']
    audit = assess_claim_citations('Satellites orbit Earth [orb-001].', [
        {'chunk_id': 'orb-001', 'chunk_text': 'Satellites orbit Earth under gravity.', 'source_url': 'https://example.org'}
    ])
    assert audit['candidate_claims'] == 1
    assert audit['claims'][0]['factual_support_verified'] is False
    assert audit['human_review_required'] is True


def test_claim_audit_attaches_post_punctuation_citation_to_its_claim():
    from app.rag.output_validation import assess_claim_citations
    audit = assess_claim_citations('Satellites orbit Earth under gravity. [orb-001]', [
        {'chunk_id':'orb-001','chunk_text':'Satellites orbit Earth under gravity.','source_url':'https://example.org'}
    ])
    assert audit['candidate_claims'] == 1
    assert audit['claims'][0]['valid_citation_ids'] == ['orb-001']
    assert audit['claims'][0]['factual_support_verified'] is False


def test_structured_output_rejects_malformed_provider_payload():
    from app.rag.output_validation import parse_structured_answer
    import pytest
    with pytest.raises(ValueError, match='invalid structured answer'):
        parse_structured_answer('{"status":"answered","answer":5}', {'orb-001'})


def test_api_structured_prompt_returns_validated_readable_response_without_provider_json(monkeypatch):
    from types import SimpleNamespace
    from app import main
    from app.services import llm
    class MockProvider:
        async def generate(self, prompt):
            assert 'JSON' in prompt
            return {'text': json.dumps({'status':'answered','answer':'Satellites move along curved paths under gravity.','citations':[],'evidence_limitations':[],'uncertainty':None,'abstention_reason':None}), 'provider':'groq','model':'mock-model','usage':{'input_tokens':10,'output_tokens':12}}
    monkeypatch.setattr(llm, 'get_provider', lambda config: MockProvider())
    monkeypatch.setattr(main, 'settings', SimpleNamespace(llm_provider='groq',groq_api_key='mock',llm_model='mock-model',llm_timeout_seconds=1,retrieval_threshold=0.01,retrieval_strong_threshold=0.45,llm_context_char_budget=24000,llm_context_token_budget=6000,embedding_revision='test'))
    response = client.post('/api/prompt', json={'question':'Why do satellites stay in orbit?','strategy':'structured'})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['provider'] == 'groq'
    assert data['structured_response']['status'] == 'answered'
    assert data['answer'] == 'Satellites move along curved paths under gravity.'
    assert data['claim_support']['candidate_claims'] == 1


def test_few_shot_examples_are_seed_backed_and_prompt_strategy_is_available():
    from app.core.config import get_settings
    from app.prompts.advanced import render_few_shot_examples
    from app.rag.service import make_prompt
    settings = get_settings()
    rendered, examples = render_few_shot_examples('What is a geostationary orbit?', settings.data_dir)
    assert examples and all(row['chunk_id'] and row['source_url'].startswith('http') for row in examples)
    prompt = make_prompt('Why do satellites stay in orbit?', [
        {'chunk_id': 'orb-001', 'title': 'Orbits', 'source_url': 'https://example.org', 'chunk_text': 'Gravity bends satellite paths.'}
    ], 'standard', 'structured')
    assert 'JSON' in prompt and 'status' in prompt and '[orb-001]' in prompt


def test_training_preflight_stops_before_loading_weights_until_quality_gates_pass():
    script = Path(__file__).resolve().parents[2] / 'scripts' / 'train_retriever.py'
    result = subprocess.run([sys.executable, str(script), '--preflight'], capture_output=True, text=True, check=True)
    payload = json.loads(result.stdout)
    assert payload['training_performed'] is False
    assert payload['status'] == 'blocked_exploratory_training_gate'
    assert payload['candidate_count'] == 116
    assert any('20 approved training pairs' in blocker for blocker in payload['blockers'])


def test_release_preflight_is_separate_and_does_not_train():
    script=Path(__file__).resolve().parents[2]/'scripts'/'train_retriever.py'
    result=subprocess.run([sys.executable,str(script),'--release-preflight'],capture_output=True,text=True,check=True)
    payload=json.loads(result.stdout)
    assert payload['training_performed'] is False
    assert payload['ready'] is False
    assert payload['reviewed_independent_cases']==0
    assert any('All independent benchmark cases require human review' in reason for reason in payload['blockers'])


def test_phase8_training_data_validator_passes_structural_checks_without_claiming_human_review():
    script = Path(__file__).resolve().parents[2] / 'scripts' / 'validate_phase8_training_data.py'
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=True)
    payload = json.loads(result.stdout)
    assert payload['status'] == 'structurally_valid_review_pending'
    assert payload['candidate_count'] == 49
    assert payload['human_verified'] is False and payload['training_gate_passed'] is False


def _copy_phase8_review_bundles(tmp_path):
    source=Path(__file__).resolve().parents[1]/'data'
    for relative in ('training/phase8-v3','evaluation/phase8-independent-v2'):
        shutil.copytree(source/relative,tmp_path/relative)


def test_training_review_persists_locally_and_validates_every_negative(tmp_path,monkeypatch):
    from app import main
    from types import SimpleNamespace
    _copy_phase8_review_bundles(tmp_path)
    monkeypatch.setattr(main,'settings',SimpleNamespace(data_dir=tmp_path))
    local=TestClient(app)
    payload=local.get('/api/training/review').json();row=payload['records'][0]
    body={'record_id':row['record_id'],'reviewer_id':'local-reviewer','scientifically_accurate':True,'positive_answers_question':True,'positive_sufficient_evidence':True,'question_ambiguous':False,'decision':'approve','negative_reviews':[{'chunk_id':n['chunk_id'],'is_irrelevant':True} for n in row['negative_candidates']]}
    incomplete={**body,'negative_reviews':body['negative_reviews'][:-1]}
    assert local.post('/api/training/review',json=incomplete).status_code==422
    assert local.get('/api/training/review').json()['counts']['pending']==115
    result=local.post('/api/training/review',json=body)
    assert result.status_code==200,result.text
    assert result.json()['review_status']=='approved'
    stored=tmp_path/'training/phase8-v3/training_reviews_local.json'
    assert stored.exists() and 'local-reviewer' in stored.read_text()
    preserved=json.loads((Path(__file__).resolve().parents[1]/'data/training/phase8-v3/training_reviews_local.json').read_text())
    assert preserved['reviews']['development_query:ear-01:nasa-earth-remote-sensing'][0]['reviewer_id']=='Ankita Lokhande'


def test_review_export_import_round_trip_is_validated_and_local(tmp_path,monkeypatch):
    from app import main
    from types import SimpleNamespace
    _copy_phase8_review_bundles(tmp_path)
    monkeypatch.setattr(main,'settings',SimpleNamespace(data_dir=tmp_path))
    local=TestClient(app);record=local.get('/api/training/review').json()['records'][0]
    review={'record_id':record['record_id'],'reviewer_id':'export-reviewer','scientifically_accurate':False,'positive_answers_question':False,'positive_sufficient_evidence':False,'question_ambiguous':False,'decision':'reject','negative_reviews':[{'chunk_id':n['chunk_id'],'is_irrelevant':False} for n in record['negative_candidates']]}
    assert local.post('/api/training/review',json=review).status_code==200
    exported=local.get('/api/training/review/export?format=json')
    assert exported.status_code==200 and 'orbitiq-training-review.json' in exported.headers['content-disposition']
    store=tmp_path/'training/phase8-v3/training_reviews_local.json';store.unlink()
    imported=local.post('/api/training/review/import',json={'format':'json','content':exported.text})
    assert imported.status_code==200,imported.text
    assert imported.json()['imported']==1
    assert local.get('/api/training/review').json()['counts']['rejected']==1


def test_heldout_review_requires_passage_judgments_and_persists_separately(tmp_path,monkeypatch):
    from app import main
    from types import SimpleNamespace
    _copy_phase8_review_bundles(tmp_path)
    monkeypatch.setattr(main,'settings',SimpleNamespace(data_dir=tmp_path))
    local=TestClient(app);payload=local.get('/api/evaluation/heldout-review').json()
    record=next(row for row in payload['records'] if row['answerable'] and row['candidate_passages'])
    judgments=[{'chunk_id':p['chunk_id'],'relevant':i==0} for i,p in enumerate(record['candidate_passages'])]
    body={'record_id':record['record_id'],'reviewer_id':'independent-reviewer','question_clear':True,'expected_behavior_correct':True,'decision':'approve','relevance_reviews':judgments}
    saved=local.post('/api/evaluation/heldout-review',json=body)
    assert saved.status_code==200,saved.text
    assert saved.json()['review_status']=='reviewed'
    assert saved.json()['quality_gates']['exploratory_training']['ready'] is False
    assert local.get('/api/evaluation/heldout-review').json()['counts']['reviewed']==1
    store=tmp_path/'evaluation/phase8-independent-v2/evaluation_reviews_local.json'
    assert store.exists() and 'independent-reviewer' in store.read_text()
    assert not (Path(__file__).resolve().parents[1]/'data/evaluation/phase8-independent-v2/evaluation_reviews_local.json').exists()


def test_heldout_csv_export_and_validated_import_round_trip(tmp_path,monkeypatch):
    from app import main
    from types import SimpleNamespace
    _copy_phase8_review_bundles(tmp_path)
    monkeypatch.setattr(main,'settings',SimpleNamespace(data_dir=tmp_path))
    local=TestClient(app);records=local.get('/api/evaluation/heldout-review').json()['records']
    record=next(row for row in records if not row['answerable'])
    review={'record_id':record['record_id'],'reviewer_id':'heldout-exporter','question_clear':True,'expected_behavior_correct':True,'decision':'approve','relevance_reviews':[]}
    assert local.post('/api/evaluation/heldout-review',json=review).status_code==200
    exported=local.get('/api/evaluation/heldout-review/export?format=csv')
    assert exported.status_code==200 and 'orbitiq-heldout-review.csv' in exported.headers['content-disposition']
    assert 'question_type' in exported.text.splitlines()[0]
    store=tmp_path/'evaluation/phase8-independent-v2/evaluation_reviews_local.json';store.unlink()
    imported=local.post('/api/evaluation/heldout-review/import',json={'format':'csv','content':exported.text})
    assert imported.status_code==200,imported.text
    assert imported.json()['imported']==1
    assert local.get('/api/evaluation/heldout-review').json()['counts']['reviewed']==1


def test_v2_validator_checks_source_and_question_leakage_without_human_approval():
    script=Path(__file__).resolve().parents[2]/'scripts'/'validate_phase8_training_v2.py'
    result=subprocess.run([sys.executable,str(script)],capture_output=True,text=True,check=True)
    payload=json.loads(result.stdout)
    assert payload['status']=='structurally_valid_all_human_review_pending'
    assert payload['candidate_count']==123
    assert payload['rows_by_split']['train']==106 and payload['rows_by_split']['validation']==17
    assert payload['heldout_source_document_count']==8
    assert payload['hard_negative_candidates']==246
    assert payload['historical_heldout_queries_checked']==21
    assert payload['human_verified'] is False and payload['training_gate_passed'] is False


def test_synthetic_triplet_optimizer_smoke_changes_only_fixture_weights():
    import torch
    from app.training import cosine_triplet_margin_loss
    torch.manual_seed(42)
    fixture=torch.nn.Embedding.from_pretrained(torch.tensor([[1.,0.],[0.,1.],[.99,.1]]),freeze=False)
    optimizer=torch.optim.AdamW(fixture.parameters(),lr=0.05)
    before=fixture.weight.detach().clone()
    anchor,positive,negative=(fixture(torch.tensor([index])) for index in (0,1,2))
    loss=cosine_triplet_margin_loss(anchor,positive,negative,margin=.5)
    optimizer.zero_grad(set_to_none=True);loss.backward()
    assert fixture.weight.grad is not None and torch.isfinite(fixture.weight.grad).all()
    optimizer.step()
    assert not torch.equal(before,fixture.weight.detach())
    assert fixture.num_embeddings==3


def test_api_abstains_on_asset_specific_measurements_without_provider_calls():
    for question in [
        'What was the exact battery voltage recorded by TDRS-17 at 12:00 UTC on 2025-01-01?',
        'What was the precise aerosol optical depth at 34.2° N, 118.3° W at 12:00 UTC on 2025-01-01?',
        'What serial number is printed on the primary reaction wheel installed in the Webb telescope?',
        'What exact fuel mass remained in a specific Starlink satellite at 2025-01-01 00:00 UTC?',
        'What was the measured temperature of a named spacecraft component at a timestamp not covered by the knowledge base?',
    ]:
        ask=client.post('/api/ask',json={'question':question})
        prompt=client.post('/api/prompt',json={'question':question})
        assert ask.status_code==prompt.status_code==200
        assert ask.json()['abstained'] is True and ask.json()['sources']==[]
        assert prompt.json()['abstained'] is True and prompt.json()['sources']==[]


def test_ai_assisted_exploratory_gate_validates_and_does_not_human_approve():
    script=Path(__file__).resolve().parents[2]/'scripts'/'train_retriever.py'
    result=subprocess.run([sys.executable,str(script),'--ai-assisted-exploratory','--preflight'],capture_output=True,text=True,check=True)
    payload=json.loads(result.stdout)
    assert payload['status']=='exploratory_training_gate_passed_preflight_only'
    assert payload['training_performed'] is False


def test_evaluation_api_exposes_measured_training_and_ai_review_artifacts():
    response=client.get('/api/evaluation')
    assert response.status_code==200
    payload=response.json()
    assert payload['ai_assisted_training']['training_performed'] is True
    assert payload['pretrained_finetuned_comparison']['heldout_answerable_cases']==35
    assert payload['ai_assisted_benchmark_review']['original_evidence_passages_scored']==127
    assert payload['answer_quality_ai_assessment']['case_count']==22
    assert client.get('/api/evaluation/training-loss').status_code==200
