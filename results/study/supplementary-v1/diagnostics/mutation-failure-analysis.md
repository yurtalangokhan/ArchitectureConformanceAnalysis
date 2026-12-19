# Full structural paired endpoint

18/33 mutations met every edit and newly violated target.
Descriptor changes confirm 10 introductions within the compared declarations.
Causal introduction remains uncertain for the other 8 hits.
[Diagnostics](mutation-diagnostics.csv) retain incidental changes and unresolved scans.

[Primary categories](failure-taxonomy.csv) use the first applicable condition after a miss.
Required removal precedes exposure, then an observed incompatible database identity,
a gated site, absent scan roots, unsupported Redis access and finally insufficient evidence.
These are retrospective explanations. Multiple contributing limitations can coexist.

- AS-M07 and TS-M06 lose an observed relation. Structural absence remains unknown.
  ES-M06 retains a potential client. Only the explicit declaration removals are certified.
  See [role witnesses](../../completeness-v1/removal-witnesses.json).
- Gated M04 calls use a gRPC channel, direct HTTP client and a named URL constant,
  respectively. The selected registration and literal rules miss these forms.
  A trace without the edit cannot distinguish an inactive path from missing telemetry.
- AS-M10 and ES-M10 originate outside the selected source roots. ES-M07 and ES-M08
  use Redis key checks beyond HTTP patterns. TS-M07 and TS-M08 add CALLS db, with
  both a relation and an identity mismatch relative to READS_FROM database.
- Source alone detects 1/33.
  AS-M03 adds the matching client. AS-M07 loses source support without proving removal.
  AS-M02 has an unresolved source endpoint. Imported addresses may assist resolution.
  Restricting support to source does not make resolution independent of configuration.
  Empty unavailable fields mean that inputs existed. Missing edits do not imply inactivity.
