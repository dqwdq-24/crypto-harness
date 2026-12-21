# Manifest to Bilingual Report Mapping

The canonical case record is `assessment_manifest.json` schema version 5. Both language reports are rendered from the same manifest.

## Top level

- `algorithm`: report section 1
- `lattice_profile`: lattice decomposition summary shown before design findings
- `tool_execution`: prepared-tool inventory plus scheme-specific external-tool execution assurance shown in report section 1.2
- `priority_tracks`: key forgery, signature forgery and security-strength conclusions
- `findings.design`: report section 2
- `findings.proof`: report section 3
- `findings.code`: report section 4
- `ratings`: report section 5 and final conclusion
- `conclusion`: report section 6

## Bilingual prose

Final user-facing prose uses:

```json
{"zh":"中文内容","en":"English content"}
```

Use this for finding names/descriptions/results/impacts/remediation, priority-track summaries, expected/actual reproduction results and final conclusion.

## Mandatory per-finding reproduction

Every final finding contains `reproduction`:

```json
{
  "scope": "FULL_PARAMETERS",
  "files": [
    {"path": "reproduce.py", "language": "python", "content": "...complete executable source..."}
  ],
  "entry_file": "reproduce.py",
  "command": "python3 reproduce.py",
  "working_directory": "repro/DESIGN-001",
  "prerequisites": ["Python 3.11"],
  "expected_result": {"zh":"...","en":"..."},
  "actual_result": {"zh":"...","en":"..."},
  "evidence_files": ["evidence/design/DESIGN-001/run.log"],
  "limitations": {"zh":"...","en":"..."}
}
```

The renderer embeds every reproduction source file and command inside the detailed finding. `scripts/materialize_reproductions.py` writes the identical source into `repro/<FINDING-ID>/`.

## Finding IDs

- Design: `DESIGN-001` and upward
- Proof: `PROOF-001` and upward
- Code: `CODE-001` and upward

## Priority track labels

- `KEY_FORGERY`: 密钥伪造 / 等价私钥 / 密钥恢复
- `SIGNATURE_FORGERY`: 签名伪造
- `SECURITY_STRENGTH`: 具体安全强度

## Ratings

`Severe` -> 严重; `High` -> 高; `Medium` -> 中; `Low` -> 低; `PENDING` -> 暂不评级（评测未完成）.

## Mandatory stability record

Every final finding also contains `stability` with validation mode, required/completed repetitions, independent seeds where applicable, success/failure counts, success rate, runtime statistics, environment fingerprint, per-run records, bilingual acceptance criterion/summary, and evidence files. Final findings require `stability.status=CONFIRMED`.

`Severe` and `High` findings additionally require `cross_validation.status=CONFIRMED`, an independent method/result description, `independent_from_primary=true`, and evidence files.

Priority tracks contain `campaigns[]` so negative results are auditable. Every in-scope parameter set must have at least one confirmed campaign for each required priority track.


## Tool-execution assurance

Schema version 5 requires `tool_execution.policy=PREPARED_TOOLS_REQUIRED`. Each required capability records `required`, `status`, and `runs[]`. A final `CONFIRMED` run must include `tool_id`, version, exact command, working directory, exit code, `ran=true`, `scheme_specific=true`, `source_derived_input=true`, bilingual result, and evidence files.

The renderer exposes this table in section 1.2 so a reader can distinguish: tool installed, tool available, and tool actually executed on the assessed scheme. A generic smoke test is never displayed as proof coverage.
