# Input and output contract

UTF-8 JSON object, exact top-level keys `schema_version` (integer 1) and `properties` (1–128 objects). Each property requires `id` (unique ASCII identifier 1–96 characters, begins with letter, then letters/digits/_.:-), `require_nonvacuous` (Boolean), `samples` (array), and optionally `claims` (object). Each sample has exactly `antecedent` and `consequent`, both Boolean or null (unknown). Empty samples are allowed. Total samples <= 10,000; input <= 1 MiB. No duplicate JSON object keys, floats, nonstandard constants, extra keys, or Boolean/integer coercion.

Claim fields (optional individually): `samples`, `opportunities`, `passed`, `failed`, `unknown`, `inactive`, `vacuity`. Counts are nonnegative integers bounded by 10,000; vacuity is one of the four exact labels below. Missing claims trigger REVIEW; contradictions trigger FAIL.

Classification per sample:

| Antecedent | Consequent | Outcome |
|---|---|---|
| true | true | passed |
| true | false | failed |
| true | null | unknown |
| false | any | inactive |
| null | any | unknown |

An opportunity is a known true antecedent, whether or not its consequent is known. Thus `samples = passed + failed + unknown + inactive` and opportunities count true antecedents, not all successes. This is an explicit conservative evidence classification, not a three-valued implication evaluator.

Vacuity status:
* `zero_samples`: empty evidence.
* `nonvacuous`: at least one known true antecedent.
* `indeterminate`: no known true antecedent but some null antecedent.
* `vacuous`: at least one sample, all antecedents known false.

Property FAIL if a known failed sample, contradicted claim, or required opportunity is definitely absent (zero_samples/vacuous). REVIEW if otherwise any unknown outcome, missing claim, zero samples, or indeterminate required opportunity. Otherwise PASS. A known vacuous property can PASS only if nonvacuity was not required, all claims are present and correct, and outcomes are known. Overall status is the greatest severity FAIL > REVIEW > PASS. Exit codes 0 PASS, 1 FAIL, 2 REVIEW, 3 invalid/unreadable/changing input. Structural errors do not produce partial results.

Read one regular local file only on POSIX (reject final-component symlinks, FIFOs, non-regular files). Open nonblocking with no-follow; compare pre-open, fd-open, fd-post-read, and final path metadata (device/inode/mode/size/mtime/ctime). Refuse oversized input and changes detected during reading; this is not a cryptographic snapshot or a guarantee against a malicious filesystem. Parent directory symlinks are not forbidden. No output file writes or network access.
