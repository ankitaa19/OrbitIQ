from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def test_health():
    r=client.get('/api/health'); assert r.status_code==200 and r.json()['chunks']>0 and r.json()['faiss_vectors']==r.json()['chunks']

def test_limitations_faq_uses_internal_reference():
    data=client.get('/api/faqs?q=exact%20current%20position').json()
    assert len(data)==1 and data[0]['source_id']=='orbitiq-live-tracking-limitation'
    assert data[0]['source_url']=='docs/responsible-ai.md#live-satellite-tracking'
def test_search_results():
    data=client.post('/api/search',json={'query':'satellites orbit falling','method':'tfidf'}).json()
    assert data['tfidf']['results'] and data['tfidf']['results'][0]['source_url']
def test_faq_search():
    data=client.get('/api/faqs?q=LEO').json(); assert data and data[0]['faq_id']=='faq-003'
def test_api_exposes_phase3_faqs_with_matching_source_metadata():
    data=client.get('/api/faqs?q=active%20and%20passive%20remote%20sensing').json()
    assert len(client.get('/api/faqs').json())==130
    assert len(data)==1
    assert data[0]['faq_id']=='phase3-faq-018'
    assert data[0]['source_id']=='nasa-science-instruments'
    assert data[0]['source_url']=='https://science.nasa.gov/learn/basics-of-space-flight/chapter12-1/'
def test_empty_question_rejected():
    assert client.post('/api/ask',json={'question':''}).status_code==422
def test_live_position_abstains():
    data=client.post('/api/ask',json={'question':'Tell me the exact current position of a satellite.'}).json()
    assert data['abstained'] is True and 'does not have live satellite tracking' in data['answer']

def test_followup_tracking_check_runs_after_query_resolution():
    data=client.post('/api/ask',json={'question':'Where is it right now?','history':[{'role':'user','content':'Tell me about Hubble.'}]}).json()
    assert data['abstained'] is True and not data['sources']
def test_live_named_targets_are_rejected_by_ask_and_prompt_routes():
    ask=client.post('/api/ask',json={'question':'Where is Hubble right now?'}).json()
    prompt=client.post('/api/prompt',json={'question':'Give me current coordinates of the Webb telescope.','strategy':'uncertainty'}).json()
    experiment=client.post('/api/prompt/experiment',json={'question':'Track Starlink 1234.'}).json()
    assert ask['abstained'] and not ask['sources']
    assert prompt['abstained'] and not prompt['sources']
    assert experiment['status']=='abstained' and not experiment['sources']
def test_prompt_experiment_reports_missing_provider():
    data=client.post('/api/prompt/experiment',json={'question':'How do satellites stay in orbit?'}).json()
    assert data['status']=='provider_unavailable' and len(data['experiments'])==5 and data['experiments'][0]['answer'] is None

def test_saved_experiment_results_are_readable_without_provider_calls():
    data=client.get('/api/prompt/experiments').json()
    assert data['summary']['planned_cases']==100
    assert len(data['experiments'])==100
    assert data['summary']['actual_provider_calls']==0
    assert all(row['answer'] is None for row in data['experiments'] if row['status']=='not_attempted_account_entitlement')
def test_provider_error_is_generic_502(monkeypatch):
    from app import main
    from fastapi.testclient import TestClient
    async def fail(*args,**kwargs): raise TimeoutError('private provider diagnostic')
    monkeypatch.setattr(main,'answer_with_metadata',fail)
    safe_client=TestClient(app,raise_server_exceptions=False)
    response=safe_client.post('/api/ask',json={'question':'Why do satellites stay in orbit?'})
    assert response.status_code==502 and 'private provider diagnostic' not in response.text

def test_gemini_entitlement_failure_is_actionable_without_provider_details():
    from app.main import provider_failure_detail
    from app.services.llm import ProviderError
    message=provider_failure_detail(ProviderError('account_entitlement','private provider body'))
    assert 'account eligibility' in message and 'did not change billing' in message
    assert 'private provider body' not in message

def test_quota_exhaustion_has_safe_provider_neutral_error():
    from app.main import provider_failure_detail
    from app.services.llm import ProviderError
    message=provider_failure_detail(ProviderError('quota_exhausted','private provider body'))
    assert 'quota was exhausted' in message and 'private provider body' not in message

def test_groq_api_response_exposes_safe_usage_and_quota_metadata(monkeypatch):
    from app import main
    from app.services import llm
    from types import SimpleNamespace
    class MockProvider:
        async def generate(self,prompt):
            return {'text':'Orbit evidence supports this explanation [orb-001].','provider':'groq','model':'openai/gpt-oss-20b','usage':{'prompt_tokens':10,'completion_tokens':8,'total_tokens':18},'quota':{'x-ratelimit-remaining-requests':'999'},'retry_attempts':1}
    monkeypatch.setattr(llm,'get_provider',lambda config:MockProvider())
    monkeypatch.setattr(main,'settings',SimpleNamespace(llm_provider='groq',groq_api_key='mock-key',llm_model='openai/gpt-oss-20b',llm_timeout_seconds=1,retrieval_threshold=0.22,embedding_revision='test',llm_context_char_budget=24000,llm_context_token_budget=6000))
    response=client.post('/api/ask',json={'question':'Why do satellites stay in orbit?'})
    data=response.json()
    assert response.status_code==200
    assert data['provider']=='groq' and data['model']=='openai/gpt-oss-20b'
    assert data['usage']['total_tokens']==18 and data['retry_attempts']==1
    assert data['quota']=={'x-ratelimit-remaining-requests':'999'}
def test_api_returns_successful_mocked_provider_answer(monkeypatch):
    from types import SimpleNamespace
    from app import main
    from app.services import llm
    class MockProvider:
        async def generate(self,prompt):
            assert 'Evidence:' in prompt
            return {'text':'A satellite continually falls around Earth while moving sideways [orb-001].','provider':'openai','model':'mock-model','usage':{'input_tokens':21,'output_tokens':9}}
    monkeypatch.setattr(llm,'get_provider',lambda config:MockProvider())
    monkeypatch.setattr(main,'settings',SimpleNamespace(llm_provider='openai',openai_api_key='mock-key',llm_model='mock-model',llm_timeout_seconds=1,retrieval_threshold=0.22,embedding_revision='test'))
    response=client.post('/api/ask',json={'question':'Why do satellites stay in orbit?'})
    assert response.status_code==200,response.text
    data=response.json()
    assert not data['abstained'] and '[orb-001]' in data['answer'] and data['sources']
    assert data['provider']=='openai' and data['model']=='mock-model' and data['usage']['output_tokens']==9

def test_evaluation_uses_corrected_per_strategy_citation_candidates():
    response=client.get('/api/evaluation')
    assert response.status_code==200
    data=response.json()
    assert data['citation_metrics']['corrected_candidate_denominator']==87
    assert data['citation_metrics']['corrected_genuine_invalid_identifiers']==0
    strategies={row['strategy']:row for row in data['prompt_comparison']['strategies']}
    assert (strategies['basic']['valid_citations'],strategies['basic']['citation_count'],strategies['basic']['invalid_citations'])==(3,3,0)
    assert (strategies['citation']['valid_citations'],strategies['citation']['citation_count'],strategies['citation']['invalid_citations'])==(46,46,0)

def test_saved_prompt_experiments_resolve_sources_for_safe_citation_links():
    response=client.get('/api/prompt/experiments')
    assert response.status_code==200
    saved=next(row for row in response.json()['experiments'] if row['source_chunk_ids'])
    source_ids={source['chunk_id'] for source in saved['sources']}
    assert set(saved['source_chunk_ids'])==source_ids
    assert all(source['source_url'] for source in saved['sources'])
