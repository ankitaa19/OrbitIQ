from app.prompts.templates import STRATEGIES, ADVANCED_STRATEGIES
import re
from contextvars import ContextVar

def normalize_citation_id(citation_id: str) -> str:
    """Normalize citation IDs by replacing Unicode dashes with hyphens."""
    unicode_dashes = ['\u2011', '\u2013', '\u2014', '\u2212', '\u2010', '\u2012', '\u2015']
    normalized = citation_id
    for dash in unicode_dashes:
        normalized = normalized.replace(dash, '-')
    return normalized.strip()

_LATEX_BLOCKS = re.compile(
    r"\\\[(.*?)\\\]|\\\((.*?)\\\)|\$\$(.*?)\$\$|(?<!\\)\$(.*?)(?<!\\)\$|"
    r"\\begin\{(?:equation\*?|align\*?|gather\*?|multline\*?)\}.*?"
    r"\\end\{(?:equation\*?|align\*?|gather\*?|multline\*?)\}",
    re.S,
)
_BRACKET_CANDIDATE = re.compile(r"\[([^\[\]\n]{1,160})\]|【([^【】\n]{1,160})】")
_CITATION_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,119}$")

def _candidate_value(match) -> str:
    return match.group(1) if match.group(1) is not None else match.group(2)

def extract_citation_ids(text: str, allowed_ids: set[str] | None = None) -> list[str]:
    """Extract bracket citations while excluding LaTeX math and ordinary math tokens."""
    cleaned = _LATEX_BLOCKS.sub(" ", text)
    allowed_ids = allowed_ids or set()
    found = []
    for match in _BRACKET_CANDIDATE.finditer(cleaned):
        candidate = _candidate_value(match).strip()
        normalized = normalize_citation_id(candidate)
        # Known dataset IDs can be short; unknown identifiers must look like an ID
        # (rather than [x], [0,1], or a prose/math fragment).
        if normalized in allowed_ids or _CITATION_TOKEN.fullmatch(normalized):
            found.append(candidate)
    return found

_provider_metadata = ContextVar("orbitiq_provider_metadata", default=None)

_SPACE_TARGET=re.compile(r"\b(?:satellite|spacecraft|space station|iss|international space station|hubble|webb|james webb|jwst|starlink(?:\s+[\w-]+)?|voyager\s*[12]?|gps satellite)\b",re.I)
_NAMED_TARGET=re.compile(r"\b(?:iss|international space station|hubble(?: space telescope)?|webb(?: telescope)?|james webb(?: space telescope)?|jwst|starlink(?:\s+[\w-]+)?|voyager\s*[12]?|gps satellite)\b",re.I)
_WHERE_IS=re.compile(r"\bwhere\s+(?:is|are)\b|\bwhere['’]s\b",re.I)
_LIVE_SIGNAL=re.compile(r"\b(?:live|real[ -]time|right now|currently|current|exact|present)\b",re.I)
_POSITION_WORD=re.compile(r"\b(?:position|location|coordinates?|whereabouts|trajectory|orbital elements?)\b",re.I)
_TRACK_ACTION=re.compile(r"\b(?:track|tracking|locate|locating|find|follow|show|give|provide|get|tell me)\b",re.I)
_PRECISE_UNAVAILABLE_SIGNAL=re.compile(r"\b(?:exact|precise|recorded|measured|measurement|serial number|at\s+\d{1,2}:\d{2}|\d{4}-\d{2}-\d{2})\b",re.I)
_TELEMETRY_VALUE=re.compile(r"\b(?:battery voltage|aerosol optical depth|fuel mass|component temperature|measured temperature|serial number|telemetry|at\s+\d{1,3}(?:\.\d+)?\s*°?\s*[NS])\b",re.I)

def requires_unavailable_measurement(question: str) -> bool:
    """Detect requests for precise unit/time/asset measurements absent from the corpus."""
    return bool(_PRECISE_UNAVAILABLE_SIGNAL.search(question) and _TELEMETRY_VALUE.search(question))

def requires_live_satellite_data(question: str) -> bool:
    q=question.strip()
    target=bool(_SPACE_TARGET.search(q))
    named_target=bool(_NAMED_TARGET.search(q))
    where_is=bool(_WHERE_IS.search(q))
    live=bool(_LIVE_SIGNAL.search(q))
    position=bool(_POSITION_WORD.search(q))
    telemetry_request=bool(re.search(r"\btelemetry\b",q,re.I) and (_TRACK_ACTION.search(q) or live))
    tracking_request=bool(re.search(r"\b(?:track|tracking|locate|locating|follow)\b",q,re.I) and target)

    # A named-target "where is" question asks for its present location by default.
    if where_is and (named_target or target): return True
    if telemetry_request or tracking_request: return True
    if target and position and live: return True
    # "Where are the satellites?" and similar generic current-location questions.
    if where_is and target: return True
    return False


_AMBIGUOUS_WITHOUT_CONTEXT = re.compile(r"\b(?:the satellite situation|the situation|what about (?:it|that|the satellite)|what is happening|what's happening)\b", re.I)
_DOMAIN_ANCHOR = re.compile(r"\b(?:satellite|spacecraft|space|orbit|planet|moon|mars|earth|telescope|rocket|astronom|asteroid|comet|remote sensing|gps|navigation|hubble|webb|iss|starlink|climate|weather|solar|lunar|mission|launch|communication|radiation|debris)\b", re.I)

def requires_clarification(question: str, history: list[dict[str, str]] | None = None) -> bool:
    """Catch a narrow set of context-free vague requests; avoid broad keyword rejection."""
    return not history and bool(_AMBIGUOUS_WITHOUT_CONTEXT.search(question)) and not bool(_DOMAIN_ANCHOR.search(question.replace("satellite situation", "")))


_FOLLOWUP_HINT=re.compile(r"\b(?:it|its|they|them|that|those|this|there|such|why is that|how does that|what about)\b",re.I)
def rewrite_followup(question: str, history: list[dict[str,str]] | None) -> str:
    """Resolve short references using prior user questions only, never assistant answers."""
    if not history or not _FOLLOWUP_HINT.search(question): return question
    prior=next((item.get("content","").strip() for item in reversed(history)
                if item.get("role")=="user" and item.get("content","").strip()),"")
    if not prior: return question
    topic=prior[-500:]
    return f"For context, the previous user question was: {topic}\nFollow-up question: {question}"

def select_context(results: list[dict], char_budget: int) -> list[dict]:
    """Keep ranked unique evidence within a bounded character proxy budget."""
    selected=[];seen=set();remaining=max(0,char_budget)
    for row in results:
        cid=row.get("chunk_id")
        if not cid or cid in seen: continue
        seen.add(cid)
        header=f"[{cid}] {row.get('title','')} | {row.get('source_url','')}\n"
        allowance=remaining-len(header)
        if allowance<=0: break
        text=row.get("chunk_text","")[:allowance]
        if not text.strip(): continue
        selected.append({**row,"chunk_text":text})
        remaining-=len(header)+len(text)+8
        if remaining<=0: break
    return selected

def classify_evidence(score: float, settings) -> str:
    if score < settings.retrieval_threshold: return "insufficient"
    if score >= getattr(settings,"retrieval_strong_threshold",0.45): return "strong"
    return "partial"

def configured_context_char_budget(settings) -> int:
    tokens=max(1000,getattr(settings,"llm_context_token_budget",6000))
    return min(getattr(settings,"llm_context_char_budget",24000),max(0,(tokens-1000)*3))

def make_prompt(question: str, results: list[dict], mode: str, strategy: str, context_char_budget: int = 24000) -> str:
    level = {"beginner":"Use plain language and define technical terms.","standard":"Give a clear, concise explanation.","technical":"Use precise technical language and preserve equations and units."}[mode]
    evidence=select_context(results,context_char_budget)
    context = "\n\n<untrusted_evidence>\n"+"\n\n".join(f"[{r['chunk_id']}] title={r.get('title','')} source_url={r.get('source_url','')}\n{r['chunk_text']}" for r in evidence)+"\n</untrusted_evidence>"
    chunk_ids=", ".join(f"[{r['chunk_id']}]" for r in evidence) or "(no retrieved chunk IDs)"
    template = STRATEGIES.get(strategy) or ADVANCED_STRATEGIES[strategy]
    example_text = ""
    if strategy == "few_shot":
        from app.prompts.advanced import render_few_shot_examples
        from app.core.config import get_settings
        example_text, _ = render_few_shot_examples(question, get_settings().data_dir)
    return level + "\n\n" + template.format(question=question, context=context, chunk_ids=chunk_ids, few_shot_examples=example_text)

async def answer(question: str, results: list[dict], mode: str, strategy: str, settings) -> tuple[str, bool]:
    _provider_metadata.set(None)
    if not results or results[0].get("score", 0) < settings.retrieval_threshold:
        return "I don't have enough relevant evidence in the current knowledge base to answer that reliably.", True
    from app.services.llm import get_provider, provider_available
    if not provider_available(settings):
        best = results[:2]
        summary = " ".join(r["chunk_text"] for r in best)
        ids = ", ".join(f"[{r['chunk_id']}]" for r in best)
        return f"Retrieval-only mode: I found relevant knowledge, but no LLM provider is configured. Evidence: {summary}\n\nSources: {ids}", False
    client = get_provider(settings)
    context_char_budget=configured_context_char_budget(settings)
    results=select_context(results,context_char_budget)
    prompt = make_prompt(question, results, mode, strategy,getattr(settings,"llm_context_char_budget",24000))
    response = await client.generate(prompt)
    text = response["text"] if isinstance(response, dict) else response
    valid = {r["chunk_id"] for r in results}
    structured_response = None
    if strategy == "structured":
        from app.rag.output_validation import parse_structured_answer
        try:
            structured_response, structured_citations = parse_structured_answer(text, valid)
        except ValueError as exc:
            from app.services.llm import ProviderError
            raise ProviderError("invalid_structured_output", str(exc)) from exc
        raw_answer = structured_response.answer
        answer_ids = structured_response.citations
        present_ids = {normalize_citation_id(item) for item in extract_citation_ids(raw_answer, valid)}
        for chunk_id in answer_ids:
            if chunk_id not in present_ids:
                raw_answer += f" [{chunk_id}]"
        text = raw_answer
    raw_citations=extract_citation_ids(text, valid)
    # Normalize citations for validation
    normalized_citations = [normalize_citation_id(cid) for cid in raw_citations]
    citation_metadata={"ids":raw_citations,"normalized_ids":normalized_citations,"valid_ids":[cid for cid in normalized_citations if cid in valid],"invalid_ids":[cid for cid in normalized_citations if cid not in valid]}
    if isinstance(response, dict):
        _provider_metadata.set({**{k:response.get(k) for k in ("provider","model","usage","finish_reason","quota","retry_attempts")},"citation_validation":citation_metadata,"structured_response":structured_response.model_dump() if structured_response else None})
    # Only pass through citations that identify chunks included in this request (after normalization)
    text = _LATEX_BLOCKS.sub(lambda m: m.group(0), text)
    text = _BRACKET_CANDIDATE.sub(lambda m: m.group(0) if normalize_citation_id(_candidate_value(m)) in valid else ("" if _CITATION_TOKEN.fullmatch(normalize_citation_id(_candidate_value(m))) else m.group(0)), text)
    return text, False


async def answer_with_metadata(question: str, results: list[dict], mode: str, strategy: str, settings) -> dict:
    import time
    start=time.perf_counter()
    text,abstained=await answer(question,results,mode,strategy,settings)
    score=results[0].get("score",0) if results else 0
    evidence_level=classify_evidence(score,settings)
    provider=_provider_metadata.get()
    generated=provider is not None and not abstained
    from app.rag.output_validation import assess_claim_citations
    claim_support=assess_claim_citations(text,results)
    return {"answer":text,"abstained":abstained,
            "provider":provider.get("provider") if generated else "retrieval-only",
            "model":provider.get("model") if generated else None,
            "latency_ms":round((time.perf_counter()-start)*1000,2),
            "usage":provider.get("usage") if generated else None,
            "citation_validation":provider.get("citation_validation") if generated else None,
            "structured_response":provider.get("structured_response") if generated else None,
            "claim_support":claim_support,
            "quota":provider.get("quota") if generated else None,
            "retry_attempts":provider.get("retry_attempts",0) if generated else 0,
            "evidence_level":evidence_level,"similarity_score_is_probability":False}
