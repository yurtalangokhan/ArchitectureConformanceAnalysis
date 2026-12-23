# Independent architecture review

Use one unmarked copy per expert. Work independently before discussing disagreements.
Review only the proposed design, the supplied reference models, policies, patches and
the pinned upstream versions. No system execution is required. Keep submissions private.

1. Locate each caller and target at the specified revision. Inspect the patch, including
   activation requirements, aliases, indirect access and incidental changes.
2. Check the proposed baseline and mutant expectations against every listed contract.
   Check direction, service identity and relation type. A missing observation cannot prove removal.
3. Assess whether the proposed intent is defensible. DECLARED concerns explicit configuration,
   POTENTIAL concerns possible code interactions, OBSERVED requires execution evidence and
   STRUCTURAL concerns the reference model. Record uncertainty when the packet is insufficient.
4. Enter accept, revise or reject in reviewer_decision. Accept only if all proposed claims
   hold. Use revise for correctable ambiguities and reject for incompatible claims.
   Give low, medium or high confidence and place any rationale or dissent in reviewer_comments.
   Leave the decision blank when unassessed. Preserve IDs and all design columns.
5. Return a UTF-8 CSV to the coordinator. Do not include names, credentials or unpublished data
   in comments. Report overlap with the study authors or prior exposure to outcomes separately.

The design fields are author proposals. They can anchor judgement. Record alternatives even
when the proposed label seems plausible. Preserve original responses before adjudication.
