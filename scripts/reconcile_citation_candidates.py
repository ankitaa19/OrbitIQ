#!/usr/bin/env python3
"""Candidate-level audit of Phase 4 stored citation metadata and parser behavior."""
import csv,json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.rag.service import normalize_citation_id,extract_citation_ids
E=ROOT/'backend/data/evaluation'; source=E/'phase4_baseline/prompt_experiments-groq.json'
data=json.loads(source.read_text(encoding='utf-8'))
old_analysis=json.loads((E/'citation_error_analysis.json').read_text(encoding='utf-8'))
old_map={}
for row in old_analysis.get('detailed_errors',[]):
 old_map.setdefault((row.get('experiment_id'),row.get('invalid_id')),[]).append(row.get('errors',[]))
rows=[]; answer_ids_with_candidates=set(); metadata_candidate_count=0; corrected=[]; by_strategy={}
for exp in data.get('experiments',[]):
 if exp.get('status')!='generated':continue
 expid=exp.get('experiment_id'); answer=exp.get('answer') or ''; source_ids=set(exp.get('source_chunk_ids') or [])
 candidates=(exp.get('citation_validation') or {}).get('ids') or exp.get('citations') or []
 if candidates: answer_ids_with_candidates.add(expid)
 for idx,raw in enumerate(candidates,1):
  metadata_candidate_count+=1; normalized=normalize_citation_id(raw)
  exact=raw in source_ids; normalized_match=normalized in source_ids
  formula=any(x in raw for x in ('\\sqrt','\\frac','\\begin','\\end')) or (raw.count('\\')>=2 and any(c in raw for c in '{}'))
  if formula:
   original='invalid · mathematical_formula'; classification='excluded_non_citation_math'; reason='Stored historical parser captured a LaTeX formula as bracket content; formula is not a citation ID.'
  elif exact:
   original='valid_exact'; classification='recognized_valid'; reason='Identifier exactly matches a retrieved evidence chunk ID.'
  elif normalized_match:
   cats=old_map.get((expid,raw),[])
   flat={x for group in cats for x in group}
   original='invalid · '+(','.join(sorted(flat)) if flat else 'exact_mismatch')
   classification='recognized_valid_after_normalization'; reason='Unicode dash and/or outer whitespace normalized to an ID in the frozen retrieved evidence.'
  else:
   cats=old_map.get((expid,raw),[]);flat={x for group in cats for x in group}
   original='invalid · '+(','.join(sorted(flat)) if flat else 'exact_mismatch')
   classification='genuine_invalid_candidate'; reason='Normalized identifier does not match any chunk ID in this experiment’s frozen evidence.'
  text_present=raw in answer
  answer_hash=hashlib.sha256(answer.encode()).hexdigest()
  old_categories=sorted({x for group in old_map.get((expid,raw),[]) for x in group})
  by_strategy.setdefault(exp.get('strategy'),[]).append({'corrected_valid':normalized_match and not formula,'formula':formula,'genuine_invalid':not normalized_match and not formula,'exact_valid':exact,'normalized_valid':normalized_match})
  rows.append({'experiment_id':expid,'case_id':exp.get('case_id'),'question':exp.get('question'),'strategy':exp.get('strategy'),'candidate_index':idx,'original_extracted_string':raw,'original_classification':original,'normalized_identifier':normalized,'corrected_parser_classification':classification,'retrieved_evidence_match_exact':exact,'retrieved_evidence_match_after_normalization':normalized_match,'answer_contains_candidate_string':text_present,'answer_sha256':answer_hash,'old_error_categories':'|'.join(old_categories),'reason':reason,'saved_answer_text':answer,'retrieved_chunk_ids':'|'.join(exp.get('source_chunk_ids') or [])})
# Reconcile independent counts from original stored candidate list.
exact_valid=sum(r['retrieved_evidence_match_exact'] for r in rows)
normalized_valid=sum(r['retrieved_evidence_match_after_normalization'] for r in rows)
formula_count=sum(r['corrected_parser_classification']=='excluded_non_citation_math' for r in rows)
genuine_invalid=sum(r['corrected_parser_classification']=='genuine_invalid_candidate' for r in rows)
recognized_valid=normalized_valid
all_gen=sum(r.get('status')=='generated' for r in data.get('experiments',[]))
# Count visible answer candidates separately; they are a different, already-sanitized representation.
visible_count=0;visible_valid=0;visible_answers=set()
for exp in data.get('experiments',[]):
 if exp.get('status')!='generated':continue
 allowed=set(exp.get('source_chunk_ids') or []); found=extract_citation_ids(exp.get('answer') or '',allowed); matched=[x for x in found if normalize_citation_id(x) in allowed];
 if matched: visible_answers.add(exp.get('experiment_id'))
 visible_count+=len(matched)
 visible_valid+=len(matched)
strategy_summary={name:{'stored_candidate_count':len(items),'corrected_candidate_denominator':sum(not x['formula'] for x in items),'corrected_valid_identifiers':sum(x['corrected_valid'] for x in items),'corrected_genuine_invalid_identifiers':sum(x['genuine_invalid'] for x in items),'historical_exact_valid':sum(x['exact_valid'] for x in items),'historical_normalized_valid':sum(x['normalized_valid'] for x in items),'corrected_validity_rate':round(sum(x['corrected_valid'] for x in items)/sum(not x['formula'] for x in items),4) if any(not x['formula'] for x in items) else None} for name,items in by_strategy.items()}
summary={'per_strategy':strategy_summary,'source_artifact':'phase4_baseline/prompt_experiments-groq.json','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'original_artifact_preserved':True,'generated_answers':all_gen,'stored_historical_candidate_count':len(rows),'historical_exact_match_valid':exact_valid,'historical_exact_match_invalid':len(rows)-exact_valid,'historical_exact_match_rate':round(exact_valid/len(rows),4) if rows else None,'normalized_valid':normalized_valid,'normalized_invalid':len(rows)-normalized_valid,'normalized_validity_rate':round(normalized_valid/len(rows),4) if rows else None,'latex_false_candidates_excluded':formula_count,'corrected_candidate_denominator':len(rows)-formula_count,'corrected_valid_identifiers':recognized_valid,'corrected_genuine_invalid_identifiers':genuine_invalid,'corrected_validity_rate':round(recognized_valid/(len(rows)-formula_count),4) if len(rows)>formula_count else None,'answers_with_stored_candidates':len(answer_ids_with_candidates),'citation_coverage':round(len(answer_ids_with_candidates)/all_gen,4) if all_gen else None,'answers_with_no_stored_candidates':all_gen-len(answer_ids_with_candidates),'saved_sanitized_answers_visible_candidate_count':visible_count,'saved_sanitized_answers_visible_valid_count':visible_valid,'saved_sanitized_answers_with_visible_candidate':len(visible_answers),'saved_answer_representation_note':'Saved answer text is a sanitized representation, not raw provider output. The visible count is normalized ID occurrences matched against frozen evidence, including repeats; it is reported separately and must not replace the stored candidate denominator.','candidate_level_csv':'phase5_citation_candidate_reconciliation.csv','method':'Candidate strings read from stored citation_validation.ids (fallback citations); exact and normalized matches compared with each row’s frozen source_chunk_ids; LaTeX expressions excluded as non-citations.'}
with (E/'phase5_citation_candidate_reconciliation.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
(E/'phase5_citation_metrics.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(summary,indent=2))
