import importlib.util
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[2]/'scripts'/'evaluate_prompts.py'
SPEC=importlib.util.spec_from_file_location('evaluate_prompts',SCRIPT)
module=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

def test_successful_experiment_is_resumable_only_for_same_inputs():
    previous={'status':'generated','prompt_hash':'p','evidence_hash':'e','provider':'gemini','model':'gemini-model'}
    current={'prompt_hash':'p','evidence_hash':'e'}
    assert module.completed_case_matches(previous,current,'gemini','gemini-model')
    assert not module.completed_case_matches(previous,{**current,'evidence_hash':'changed'},'gemini','gemini-model')
    assert not module.completed_case_matches(previous,current,'gemini','different-model')
    failed={**previous,'status':'provider_error'}
    assert not module.completed_case_matches(failed,current,'gemini','gemini-model')

def test_insufficient_evidence_abstention_is_resumable_without_provider_calls():
    previous={'status':'evidence_abstention','prompt_hash':'p','evidence_hash':'e','provider':'groq','model':'openai/gpt-oss-20b','request_count':0}
    current={'prompt_hash':'p','evidence_hash':'e'}
    assert module.completed_case_matches(previous,current,'groq','openai/gpt-oss-20b')

def test_experiment_results_persist_atomically(tmp_path):
    target=tmp_path/'experiments.json'
    module.persist(target,{'experiments':[{'id':'x'}]})
    assert target.exists() and not target.with_suffix('.tmp').exists()
    assert 'x' in target.read_text()
