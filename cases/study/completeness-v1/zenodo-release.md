# Proposed replication deposit

**Draft only.** No release, upload, DOI or independent review is implied. [Metadata draft](../../../results/study/completeness-v1/zenodo-metadata.json) requires author approval.

1. Verify author order, affiliations, ORCIDs, publication date and article identifiers with the authors. Omit unassigned identifiers. Check subject licenses, redistribution rights and local execution metadata before any external deposit.
2. Run the [reproduction checks](../../../docs/reproduction.md) from a clean Git checkout. Record the final commit, interpreter and package versions. Compare the [completeness analysis manifest](../../../results/study/completeness-v1/manifest.json) with a fresh output directory.
3. Prepare a clean distribution of the reviewed files without repository history, preserving Git attributes, licenses, raw inputs, both result families and all design files. Test restoration in a separate directory. An archive that changes line endings can invalidate historical checksums.
4. Include a short landing document pointing to the study report, original release limitations, review status and reproduction steps. Exclude virtual environments, caches, live credentials, unreviewed captures, private reviewer submissions, upstream checkouts and temporary workspaces.
5. Record a separate checksum for the final bundle. Obtain explicit approval before uploading or publishing anything. If a DOI is eventually assigned, relate the exact software version to the article and retain the original artifact hashes.
