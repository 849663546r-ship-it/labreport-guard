# LabReport Guard

An [OpenMinion](https://github.com/OpenMinion/openminion) 0.1 Python SDK agent
that checks a student lab report for gaps before submission — missing
sections, missing figure captions, and leftover placeholders such as
"此处粘贴" (paste result here) that students forget to replace.

Built for **Cortensor Hackathon #5**.

## Design rule

Code collects the facts, the model only reasons over them. A deterministic
scanner (`scan_report`) checks required sections / figure captions /
placeholders; the OpenMinion agent is forced to call that scanner as a
run-scoped tool and may only turn its facts into a fix-list. It cannot
invent sections or figures that are not in the report.

## Run it

Offline (no model, no API key):

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python labreport_guard.py examples/sample_report.txt --offline
python labreport_guard.py examples/sample_report.txt --json
```

Model-backed (OpenMinion agent):

```bash
openminion setup            # pick a provider, e.g. cortensor-portal
python labreport_guard.py examples/sample_report.txt
```

If no provider is configured, the model run fails cleanly and the tool
falls back to the offline scan with exit code 2.

Tests:

```bash
pip install pytest && python -m pytest tests -q
```

## Example output (offline)

```
Verdict: needs fixes  (score 90/100)
Figure captions found: 3
WARNING: 1 placeholder(s) left (e.g. '此处粘贴') — paste the missing results before submitting.
```

## OpenMinion building blocks tested

- **Python SDK `Agent` + run-scoped `@tool`** (`min_scope="READ_ONLY"`,
  `idempotent=True`), `forced_tools` so the scanner always runs first.
- **Sessions** (`session_id="labreport-guard"`).
- **Provider setup** via `openminion setup --list-providers`
  (Cortensor Portal is listed as an experimental hosted path).
- **Failure behaviour**: with no provider configured, `Agent.run` raises
  `ConfigManagerError: config file not found: .openminion/agents.json`
  instead of a friendly "run setup first" message — we catch it and fall
  back to the deterministic scan. A clearer first-run error would help
  new builders.
- **Task-context cap**: report text is truncated to 11k chars to stay
  under the SDK's 12,000-char task context limit.

## What we learned

- Forced tools make small agents trustworthy: the verdict is reproducible
  offline, and the model only writes the human-readable fix-list.
- First-run UX is the rough edge: install works, but the path from
  `pip install openminion` to a configured provider needs one obvious
  command in the error message itself.

## License

MIT
