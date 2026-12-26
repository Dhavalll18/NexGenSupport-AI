# Interview notes: NexGenSupport AI

- **Problem:** Answer support questions from a small collection of company documents.
- **Pipeline:** Parse PDF/DOCX/TXT/Markdown → split passages → optional Gemini embeddings → PostgreSQL vector storage → retrieve relevant text → grounded response with source references.
- **Local fallback:** SQLite plus keyword overlap and extracted evidence, explicitly labeled. This is not vector retrieval.
- **Auth:** One admin account from environment configuration; expiry-checked signed JWT.
- **Limitations:** no multi-tenant isolation; external API requires a key; exact pgvector search rather than ANN index; image-only PDFs are not OCR'd.
- **Testing:** local integration tests cover authenticated document management and question-answering lifecycle. Optional disposable PostgreSQL test uses mocked embeddings and answers. Real Gemini calls require configuration.

Do not claim a latency benchmark, accuracy percentage, production deployment or customer count without evidence.
