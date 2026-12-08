# Viva preparation: questions and answers

1. **What problem does OrbitIQ address?** It demonstrates evidence retrieval for natural-language space science questions and shows provenance with responses.
2. **Why use RAG?** Retrieval supplies task-relevant evidence to a generator and allows sources and abstentions to be exposed.
3. **What is an embedding?** A learned numeric representation of text in which useful semantic relationships are reflected in vector geometry.
4. **How does cosine retrieval work?** Normalize vectors and rank by their dot product, which then equals cosine similarity.
5. **What is TF-IDF?** A sparse lexical weighting scheme balancing within-document term frequency against collection-level rarity.
6. **How does TF-IDF differ from dense search?** TF-IDF relies on lexical overlap; dense representations can match paraphrases, subject to model quality.
7. **What is FAISS?** A library for efficient similarity search over dense vectors. OrbitIQ uses `IndexFlatIP` with normalized vectors and persists the index plus metadata sidecar.
8. **How are hallucinations mitigated?** Evidence thresholds, grounded prompt instructions, source display, and abstention; these reduce risk but cannot guarantee correctness.
9. **What is the corpus size?** 194 searchable chunks across 42 documents and URLs, with 130 FAQs; 23 chunks and 20 FAQs are the unchanged reviewed seed, while 171 chunks and 110 FAQs are generated additions.
10. **Can it track satellites?** No. No live orbital data or telemetry service is integrated.
11. **Why compare retrieval methods?** A shared relevance set can reveal tradeoffs between lexical and semantic matching.
12. **What is MRR?** The average reciprocal rank of the first relevant result.
13. **What does nDCG measure?** Ranking quality with position discount, normalized against an ideal ordering.
14. **What are the main limitations?** The corpus and 50 expected-source checks remain modest and author-curated, prompt quality has no human scores, provider credentials were unavailable during verification, and source reuse must be reviewed per page.
15. **How are API keys protected?** They are configured in the backend environment and never sent to the browser.
