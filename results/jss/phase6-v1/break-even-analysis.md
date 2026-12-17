# Decision loss and break-even conditions

For each labelled stratum, L = C_FS × N_FS + C_FV × N_FV + C_U × N_U.
Subtract the alternatives' observed counts before multiplying by costs.
These hypothetical coefficients are illustrative. They are unrelated to measured review time.

For the 173 full structural mutant decisions ECAC has lower loss than Naive Union
exactly when **9 C_FS + 5 C_FV > 123 C_U**. Equality is a tie.
ECAC, Witness-Only Union and the scoped variant have identical loss coefficients.
A declaration certificate cannot close structural absence.

The [grid](cost-sensitivity.csv) crosses FS costs [0, 1, 2, 5, 10, 15, 20, 30, 40, 50, 75, 100],
FV costs [0, 1, 3, 5, 10, 20] and UNKNOWN costs [1, 2, 5].
ECAC is cheaper than Naive Union in 88/216 full-view combinations and ties in
0. Grid proportions depend on the chosen coefficients and have no probabilistic meaning.

On the separately reviewed declaration targets, each correct transition from UNKNOWN saves
C_U. There are 7 such transitions and 0 newly incorrect decisions. See the
[role-specific losses](decision-utility.csv). No utility is assigned to unlabelled outcomes.
