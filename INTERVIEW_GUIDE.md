# Interview notes: NexGenSupport AI

- **Problem:** Answer support questions from a small collection of company documents.
- **Pipeline:** Parse PDF/DOCX/TXT/Markdown → split passages → optional Gemini embeddings → PostgreSQL vector storage → retrieve relevant text → grounded response with source references.
- **Local fallback:** SQLite plus keyword overlap and extracted evidence, explicitly labeled. This is not vector retrieval.
- **Auth:** One admin account from environment configuration; expiry-checked signed JWT.
- **Limitations:** no multi-tenant isolation; external API requires a key; exact pgvector search rather than ANN index; image-only PDFs are not OCR'd.
- **Testing:** local integration tests cover authenticated document management and question-answering lifecycle. Optional disposable PostgreSQL test uses mocked embeddings and answers. Real Gemini calls require configuration.

Do not claim a latency benchmark, accuracy percentage, production deployment or customer count without evidence.

## 45-second walkthrough
NexGenSupport ingests authorized text documents, chunks them and persists them. With Gemini embeddings, PostgreSQL pgvector handles cosine similarity. Indexed full-text retrieval supplies exact terms, and reciprocal rank fusion combines rankings without comparing incompatible raw scores. The retrieved context goes to Gemini; the frontend shows streamed draft text and only stores the completed answer after checking numbered citations. Invalid or unavailable model output falls back to excerpts. 

## Demo and trust boundaries
Public demo is deliberately separate: five fictional policies, deterministic keyword lookup, no admin credentials, no database mutations, no Google API calls. It is not a public Gemini model. Private admin routes check signed expiring bearer tokens. In production add a distributed rate limiter, tenant isolation and lifecycle controls.

## Explain evaluation
The synthetic evaluation has eight positive and two unrelated queries. Recall@3 is the share of answerable questions whose expected source appeared in the top three; MRR@3 rewards higher ranks. No-match accuracy measures the negative cases only. It measures local retrieval, not whether generated answers are factually correct. CI separately checks PostgreSQL with fixed test vectors. Cite the fixture size and avoid broad claims.

## Demo script
Open the public demo and ask about warranty, returns and support hours. Expand citations. In your own admin workspace, upload a fictional policy and ask a grounded question. Explain semantic, keyword and hybrid modes. Show a missing-information query and explain the fallback.
