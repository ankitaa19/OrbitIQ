# OrbitIQ Viva Questions and Answers

1. **What problem does OrbitIQ address?** It helps users ask space-science questions and see retrieved evidence and source attribution with each answer.
2. **Why restrict the domain?** Focused domain content makes evidence review and evaluation more tractable than general-purpose Q&A.
3. **What is RAG?** Retrieval-augmented generation retrieves context first, then conditions a language model on that context.
4. **Why use retrieval?** It supplies relevant source text and makes answers easier to inspect and cite.
5. **What is an embedding?** A numeric vector representing semantic features of text for similarity comparisons.
6. **Which embedding model is used?** The project configures Sentence Transformers `all-MiniLM-L6-v2` at a pinned revision.
7. **Was the embedding model trained here?** No. It is used for pretrained inference; there was no training or fine-tuning.
8. **What role does FAISS play?** It stores/searches dense vectors efficiently and persists the vector index.
9. **What is the index fingerprint for?** It detects changes in corpus, model, or revision that require rebuilding the index.
10. **What is TF-IDF?** A lexical weighting scheme that emphasizes terms distinctive to a document.
11. **How does dense retrieval differ?** It can match semantically similar text even when wording differs.
12. **What is hybrid RRF?** Reciprocal rank fusion combines ranked outputs by adding inverse rank contributions with a rank constant.
13. **Why is dense still the default?** It performed best on the small held-out set; hybrid remains available but underperformed there.
14. **What does Hit@5 mean?** The share of queries with at least one relevant source among the top five results.
15. **How is precision@k defined here?** Relevant retrieved sources divided by fixed k; missing positions count as nonrelevant.
16. **What is MRR?** Mean reciprocal rank of the first relevant result across queries.
17. **What does nDCG measure?** Ranking quality with greater gain for relevant results appearing earlier.
18. **What are the evaluation splits?** 30 development, 20 validation, and 10 newly authored held-out test queries.
19. **Are the labels independent?** No. They are project-author source-level judgments, not independent expert annotations.
20. **Why keep a held-out split?** It helps avoid using the same questions for method selection and final comparison.
21. **What does source-level judgment mean?** A query is labeled by its expected source document, not by independently annotated relevant chunks.
22. **How were chunk metrics treated?** As an inferred proxy from chunks belonging to relevant source documents, not human chunk labels.
23. **What did the candidate-pool investigation find?** Hybrid Hit@5 changed from .50 at pool 5 to .60 at pool 10; pool size explained the prior discrepancy.
24. **Why is hybrid not declared superior?** Its held-out Hit@5 was .60 versus .70 for dense, and the dataset is small.
25. **How does the API handle current satellite position requests?** It deterministically abstains because there is no live tracking or telemetry feed.
26. **How are educational orbit questions distinguished?** The safety logic combines named targets and explicit location/tracking/current-position intent rather than blocking all mentions of satellites.
27. **How are citations constrained?** Generated citation candidates are normalized and validated against IDs in the retrieved evidence set.
28. **Does a valid citation ID prove the fact?** No. It only proves the identifier points to retrieved evidence; claim-level support requires human assessment.
29. **What caused the historical citation metric error?** The old parser treated math as citations and analyzed already-sanitized answer text instead of original stored candidate metadata.
30. **What is the corrected historical identifier rate?** 87 of 87 genuine candidate IDs matched evidence after math false positives and Unicode normalization were handled; coverage is 32 of 80 answers with stored candidate metadata.
31. **Does that mean every answer is factually correct?** No. Identifier validity is separate from factual correctness, grounding, and completeness.
32. **What prompt strategies were compared?** Basic, role, grounded, citation-focused, and uncertainty-focused strategies.
33. **How was prompt comparison controlled?** Strategies for a question used the same frozen retrieved evidence and consistent generation settings.
34. **What are the human-review results?** No subjective scores have been entered; review is pending.
35. **What is prompt injection?** Malicious instructions embedded in a user message or retrieved text that attempt to override system rules.
36. **How does OrbitIQ mitigate it?** It separates untrusted evidence from instructions, constrains output to evidence, filters citations, and tests representative probes.
37. **Do these tests prove injection resistance?** No; automated tests cover narrow cases and do not establish comprehensive robustness.
38. **What is retrieval-only fallback?** If no provider is configured or generation is unavailable, the API can return retrieved evidence without cloud generation.
39. **How are API keys protected?** Provider credentials are loaded by the backend from local environment configuration and must not be placed in frontend code.
40. **What is the role of CORS?** It controls which browser origins may make cross-origin API requests; it is configured for the local frontend origins.
41. **Why check HTTP response status in the frontend?** A valid JSON error payload can accompany a non-2xx status and must not be treated as a successful result.
42. **How are stale results prevented?** Request identifiers invalidate earlier pending work when the question changes or a new request begins.
43. **How is the project divided into services?** Next.js presents the UI; FastAPI validates requests and coordinates retrieval and generation; the retrieval engine handles sparse/dense search.
44. **What is an evaluation artifact?** A persisted machine-readable record of a specific experiment, its settings, outcomes, and provenance.
45. **Why preserve historical artifacts?** They support auditability and prevent corrected calculations from overwriting the original evidence.
46. **What does an abstention signify?** The system declines to answer when the request requires unavailable live data or retrieved evidence is insufficient.
47. **What are the main dataset limitations?** It is a small curated space-science corpus with uneven coverage and author-reviewed source summaries.
48. **What is the strongest scientific limitation?** Small, author-curated judgments and pending human answer review prevent broad accuracy claims.
49. **What is the frontend’s role in transparency?** It displays answer mode, provider/model, usage/latency, citations, and source evidence.
50. **What would you improve next?** Expand independently reviewed data, conduct blinded multi-reviewer answer scoring, broaden safety tests, and evaluate with larger external benchmarks.
