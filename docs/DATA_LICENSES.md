# Dataset licenses

| Dataset | Pinned revision | Upstream license | Intended use |
|---|---|---|---|
| FinQA | `0f16e2867befa6840783e58be38c9efb9229d742` | MIT | Numerical and evidence-retrieval benchmark |
| TAT-QA | `870accc41953dcde885aabeb963d94aabdc0fbc3` | MIT | Hybrid table/text reasoning benchmark |
| SEC EDGAR filings | Accession-level manifest | Public regulatory filings; SEC access policy applies | Primary corpus |

The repository records benchmark annotations and small locked fixtures with attribution. Raw SEC
documents are downloaded from their original URLs and are not redistributed through Git.

License files were verified directly from the upstream repositories before benchmark ingestion.
Pinned revisions prevent an upstream dataset change from silently altering evaluation.

