# Codex assertion vacuity evidence audit

An original, deterministic offline Codex skill for auditing explicitly sampled finite implication evidence. Not a simulator, model checker, temporal assertion evaluator, or hardware certification tool.

## Try the helper (POSIX, Python 3)
```sh
git clone https://github.com/3more102/codex-skill-assertion-vacuity-evidence-audit.git
cd codex-skill-assertion-vacuity-evidence-audit
python3 .agents/skills/assertion-vacuity-evidence-audit/scripts/audit.py examples/pass.json
python3 -m unittest discover -s tests -v
```

The bundled examples and tests contain synthetic evidence. See the [schema](.agents/skills/assertion-vacuity-evidence-audit/references/schema.md). Exit codes: 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID.

## Install for a local repository
From the clone directory, set DEST to your target repository's skill directory. Never overwrite an existing skill.

```sh
DEST=/absolute/path/to/your/repository/.agents/skills
mkdir -p "$DEST"
test ! -e "$DEST/assertion-vacuity-evidence-audit" && test ! -L "$DEST/assertion-vacuity-evidence-audit" && cp -R .agents/skills/assertion-vacuity-evidence-audit "$DEST/"
```

Ask Codex to use `$assertion-vacuity-evidence-audit` on admitted local evidence. The helper does not mutate evidence. Runtime integration is not claimed.

## Verification

41 native test methods and 240 independent synthetic evidence cases, each executed twice with deterministic outcome verification. Reproduce the independent oracle from the clone root:

```sh
python3 evidence/independent_oracle.py .agents/skills/assertion-vacuity-evidence-audit/scripts/audit.py
```

See [official Codex skill documentation](https://learn.chatgpt.com/docs/build-skills).
