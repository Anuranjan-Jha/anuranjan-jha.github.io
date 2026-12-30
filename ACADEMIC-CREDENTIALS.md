# Technical training and credentials

- Edit [academic-credentials.json](academic-credentials.json) for reviewed technical training entries. Each row should cite the official programme or certificate and the public profile record establishing participation.
- The existing daily `sync_research_news.py` workflow reads only public ORCID qualifications for the exact ORCID iD. It accepts issuer-asserted records whose source organisation matches the named provider, and relevant training titles with public dates. It does not read private records, scrape LinkedIn, or publish any DOI.
- The generated `training_credentials` snapshot in research-news.json is managed automatically. On a successful source check it reflects current public records; on a temporary failure it retains the last checked public snapshot.
- Duplicate issuer/title/year entries are reconciled in favor of reviewed entries. Conference presentations, awards, review credits, and other already represented activities are not reclassified as technical certificates.
- LinkedIn-only certificate listings are not a reliable automatic source. Add an individually verified public record to the curated data when an issuer does not publish an ORCID qualification.
- The homepage's technical-training list is generated from these records. No changes are made to the CV generator, report paths, publication list, or DOI registration.

The undergraduate rank clarification is applied only during the website build. The source award and education fields consumed by the fixed-format CV remain unchanged.
