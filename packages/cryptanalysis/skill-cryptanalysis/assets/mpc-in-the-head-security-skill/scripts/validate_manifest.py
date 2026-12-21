#!/usr/bin/env python3
"""Fail-closed structural/evidence checks; NEVER a cryptographic certification."""
import argparse
import json
from pathlib import Path
from _common import FAMILIES, MIN_RUNS, TRACKS, check_evidence, digest, read_manifest
from hash_evidence import collect

SEVERITIES = ("Severe", "High", "Medium", "Low")
PROTOCOL_FIELDS = ("witness_relation", "parties", "rounds", "commitment",
                   "challenge_derivation", "opened_views", "seed_schedule",
                   "transcript_format", "verifier_relation")


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def valid_command(value):
    return isinstance(value, list) and bool(value) and all(filled(arg) for arg in value)


def validate(m: dict, case: Path, final: bool = False) -> list[str]:
    errors = []
    def require(ok, message):
        if not ok:
            errors.append(message)

    require(m.get("schema_version") == 1, "schema_version must be 1")
    a = m.get("algorithm", {})
    if not isinstance(a, dict):
        return errors + ["algorithm must be an object"]
    require(a.get("category") == "SIGNATURE", "only SIGNATURE is supported; KEM/PKE needs a new game profile")
    require(a.get("family") in FAMILIES, "unrecognized MPCitH family route")
    sets = a.get("parameter_sets", [])
    require(isinstance(sets, list), "parameter_sets must be a list")
    if not isinstance(sets, list):
        sets = []
    ids = [p.get("id") for p in sets if isinstance(p, dict)]
    ids_valid = len(ids) == len(sets) and all(filled(x) for x in ids)
    require(ids_valid and len(ids) == len(set(ids)) if ids_valid else False,
            "parameter set ids must be nonempty and unique")
    if not ids_valid:
        ids = []
    if not final:
        return errors
    require(m.get("assessment_state") == "FINAL", "assessment_state must be FINAL")
    require(filled(a.get("name")) and filled(a.get("version")), "source-backed algorithm name and version required")
    require(a.get("claimed_game") in ("EUF-CMA", "SUF-CMA"), "claimed signature game required")
    require(bool(sets), "at least one exact parameter set required")
    sources = m.get("sources")
    require(isinstance(sources, list) and bool(sources), "real versioned sources required")
    for n, record in enumerate(sources if isinstance(sources, list) else []):
        if not isinstance(record, dict):
            errors.append(f"source {n}: expected object")
            continue
        value = record.get("path")
        path = Path(value) if isinstance(value, str) else Path("")
        declared = record.get("sha256")
        require(path.is_absolute() and path.is_file() and not path.is_symlink() and
                path.resolve() == path and isinstance(declared, str) and len(declared) == 64 and
                all(c in "0123456789abcdef" for c in declared.lower()) and declared == digest(path),
                f"source {n}: source file/sha256 missing or changed")
        require(filled(record.get("anchor")), f"source {n}: section/page/line anchor missing")
    tracks = m.get("priority_tracks", {})
    require(isinstance(tracks, dict) and set(tracks) == set(ids), "exactly one set of tracks per parameter id")
    tools = m.get("tools", [])
    require(isinstance(tools, list), "tools must be a list")
    tools = tools if isinstance(tools, list) else []
    campaigns_seen = set()
    evidence_seen = set()
    for param in sets:
        if not isinstance(param, dict):
            continue
        pid = param.get("id")
        if not filled(pid):
            continue
        require(filled(param.get("source_anchor")), f"{pid}: parameter source anchor required")
        require(isinstance(param.get("parameters"), dict) and bool(param["parameters"]),
                f"{pid}: source-derived exact estimator input parameters required")
        proto = param.get("protocol", {})
        require(isinstance(proto, dict), f"{pid}: protocol object required")
        proto = proto if isinstance(proto, dict) else {}
        for field in PROTOCOL_FIELDS:
            value = proto.get(field)
            if field in ("parties", "rounds"):
                require(isinstance(value, int) and not isinstance(value, bool) and value > 0,
                        f"{pid}: protocol.{field} must be positive integer")
            else:
                require(filled(value), f"{pid}: protocol.{field} must describe exact construction")
        require(proto.get("parties", 0) > 1 if isinstance(proto.get("parties"), int) else False,
                f"{pid}: at least two MPC parties required")
        pt = tracks.get(pid, {}) if isinstance(tracks, dict) else {}
        local_campaigns = set()
        require(isinstance(pt, dict) and set(pt) == set(TRACKS), f"{pid}: three exact priority tracks required")
        for track in TRACKS:
            data = pt.get(track, {}) if isinstance(pt, dict) else {}
            require(isinstance(data, dict) and data.get("status") == "COMPLETE", f"{pid}/{track}: status must be COMPLETE")
            if not isinstance(data, dict):
                continue
            campaigns = data.get("campaigns")
            require(isinstance(campaigns, list) and bool(campaigns), f"{pid}/{track}: campaign required (negative trials count)")
            for campaign in campaigns if isinstance(campaigns, list) else []:
                if not isinstance(campaign, dict):
                    errors.append(f"{pid}/{track}: invalid campaign object")
                    continue
                cid = campaign.get("id")
                require(filled(cid) and cid not in campaigns_seen, f"{pid}/{track}: unique campaign id required")
                if filled(cid):
                    campaigns_seen.add(cid)
                    local_campaigns.add(cid)
                kind = campaign.get("kind")
                require(kind in MIN_RUNS, f"{pid}/{track}: unknown campaign kind")
                runs = campaign.get("runs")
                require(isinstance(runs, int) and not isinstance(runs, bool) and
                        runs >= MIN_RUNS.get(kind, 10**12), f"{pid}/{track}: insufficient independent runs")
                if kind == "stochastic":
                    require(isinstance(campaign.get("independent_seeds"), int) and
                            campaign["independent_seeds"] >= 30,
                            f"{pid}/{track}: at least 30 independent seeds required")
                require(campaign.get("status") == "COMPLETE" and
                        campaign.get("scope") == "FULL_PARAMETERS" and
                        campaign.get("input_parameters") == param.get("parameters") and
                        campaign.get("outcome") in ("POSITIVE", "NEGATIVE", "INCONCLUSIVE"),
                        f"{pid}/{track}: executed exact full-parameter input/scope/outcome required")
                require(filled(campaign.get("source_anchor")) and valid_command(campaign.get("command")),
                        f"{pid}/{track}: source anchor and exact argv required")
                ev = campaign.get("evidence")
                require(check_evidence(case, ev), f"{pid}/{track}: hashed case-local run evidence required")
                if isinstance(ev, dict) and ev.get("path") in evidence_seen:
                    errors.append(f"{pid}/{track}: campaign evidence reused across tracks")
                if isinstance(ev, dict):
                    evidence_seen.add(ev.get("path"))
                if campaign.get("outcome") == "POSITIVE":
                    require(check_evidence(case, campaign.get("success_predicate_evidence")),
                            f"{pid}/{track}: target-game success predicate evidence required")
            if track in ("KEY_FORGERY", "SIGNATURE_FORGERY"):
                game = data.get("game", {})
                if not isinstance(game, dict):
                    game = {}
                require(game.get("type") in ("KEY_RECOVERY", "EUF-CMA", "SUF-CMA"),
                        f"{pid}/{track}: explicit game required")
                require(game.get("type") == ("KEY_RECOVERY" if track == "KEY_FORGERY" else a.get("claimed_game")),
                        f"{pid}/{track}: wrong target security game")
                require(filled(game.get("verifier_source_anchor")) and valid_command(game.get("verifier_command")),
                        f"{pid}/{track}: original target verifier path/argv required")
                verifier_source = game.get("verifier_source")
                require(isinstance(verifier_source, dict) and any(
                    isinstance(src, dict) and src.get("path") == verifier_source.get("path") and
                    src.get("sha256") == verifier_source.get("sha256")
                    for src in sources if isinstance(sources, list)),
                    f"{pid}/{track}: target verifier must be linked to inventoried exact source")
                require(game.get("target_key_origin") == "INDEPENDENT_FIXED_CHALLENGE",
                        f"{pid}/{track}: attacker-chosen key is not the target")
                for field in ("target_public_key", "target_key_issuance_evidence", "predicate_evidence") + (("freshness_evidence",) if track == "SIGNATURE_FORGERY" else ()):
                    require(check_evidence(case, game.get(field)), f"{pid}/{track}: missing hashed {field}")
            if track == "SECURITY_STRENGTH":
                matches = [t for t in tools if isinstance(t, dict) and
                           t.get("kind") in ("EXTERNAL_ATTACK_ESTIMATOR", "SELF_AUTHORED_ESTIMATOR") and
                           t.get("parameter_id") == pid]
                require(bool(matches), f"{pid}: concrete-strength estimator required (external or self-authored)")
                for t in matches:
                    for field in ("name", "version", "commit", "model", "quantum_model",
                                  "source_anchor", "cost_unit", "tool_origin", "attack_objective"):
                        require(filled(t.get(field)), f"{pid}: estimator {field} missing")
                    if t.get("kind") == "EXTERNAL_ATTACK_ESTIMATOR":
                        require(t.get("independent") is True and valid_command(t.get("command")) and
                                t.get("input_parameters") == param.get("parameters"),
                                f"{pid}: external estimator must be independent with actual inputs")
                    else:
                        require(t.get("independent") is False and valid_command(t.get("command")) and
                                t.get("input_parameters") == param.get("parameters"),
                                f"{pid}: self-authored estimator must be labeled independent=false with actual inputs")
                    for field in ("classical_bits", "quantum_bits", "memory_bits"):
                        v = t.get(field)
                        require(isinstance(v, (int, float)) and not isinstance(v, bool) and
                                0 < v < float("inf"), f"{pid}: estimator {field} missing")
                    probability = t.get("success_probability")
                    require(isinstance(probability, (int, float)) and not isinstance(probability, bool) and
                            0 < probability <= 1, f"{pid}: estimator success probability missing")
                    require(check_evidence(case, t.get("evidence")) and
                            check_evidence(case, t.get("cross_check_evidence")),
                            f"{pid}: estimator output and independent cross-check evidence required")
        catalog = param.get("attack_catalog", [])
        require(isinstance(catalog, list) and bool(catalog), f"{pid}: attack applicability catalog required")
        for item in catalog if isinstance(catalog, list) else []:
            if not isinstance(item, dict):
                errors.append(f"{pid}: attack catalog entry must be object")
                continue
            require(filled(item.get("name")) and filled(item.get("source_anchor")),
                    f"{pid}: attack hypothesis with source anchor required")
            app = item.get("applicability")
            require(app in ("APPLICABLE", "NOT_APPLICABLE"), f"{pid}: unknown attack applicability blocks final")
            if app == "APPLICABLE":
                require(isinstance(item.get("campaign_ids"), list) and
                        bool(item["campaign_ids"]) and all(cid in local_campaigns for cid in item["campaign_ids"]),
                        f"{pid}: applicable attack needs executed campaign ids")
            elif app == "NOT_APPLICABLE":
                require(filled(item.get("reason")), f"{pid}: exclusion must be explained")
    if a.get("family") == "OTHER":
        require(a.get("profile_reviewed") is True, "OTHER construction requires reviewed source-derived profile")
    coverage = m.get("coverage", {})
    require(isinstance(coverage, dict) and coverage.get("design") == "COMPLETE", "design coverage incomplete")
    for dimension, present_flag, required_kind in (("proof", "proof_claimed", "FORMAL_PROOF"),
                                                   ("code", "has_implementation", "IMPLEMENTATION_AUDIT")):
        claimed = a.get(present_flag) is True
        require(isinstance(coverage, dict) and coverage.get(dimension) == ("COMPLETE" if claimed else "NOT_APPLICABLE"),
                f"{dimension} coverage must be COMPLETE or justified NOT_APPLICABLE")
        if claimed:
            relevant = [t for t in tools if isinstance(t, dict) and t.get("kind") == required_kind]
            require(bool(relevant), f"{dimension}: source-specific actual execution required")
            for t in relevant:
                require(t.get("scheme_specific") is True and filled(t.get("source_anchor")) and
                        t.get("source_sha256") in [s.get("sha256") for s in sources if isinstance(s, dict)] and
                        valid_command(t.get("command")) and t.get("status") == "EXECUTED" and
                        t.get("exit_code") == 0 and check_evidence(case, t.get("evidence")),
                        f"{dimension}: pinned source, executed command and hashed evidence required")
            if dimension == "proof":
                require(any(filled(t.get("obligation")) and isinstance(t.get("runs"), int) and
                            t["runs"] >= 2 for t in relevant),
                        "proof: scheme-specific formal obligation and repeated execution required")
            else:
                capabilities = {t.get("capability") for t in relevant if isinstance(t.get("capability"), str)}
                require({"BUILD_KAT", "STATIC", "SANITIZER", "FUZZ", "REFERENCE_DIFFERENTIAL"} <= capabilities,
                        "code: actual build/KAT, static, sanitizer, fuzz and reference differential required")
                require(any(t.get("capability") == "FUZZ" and isinstance(t.get("runs"), int) and
                            t["runs"] >= 3 for t in relevant), "code: three independent fuzz campaigns required")
                paths = [t.get("evidence", {}).get("path") for t in relevant if isinstance(t.get("evidence"), dict)]
                require(len(paths) == len(set(paths)), "code: distinct audit logs required per capability")
    findings = m.get("findings", {})
    require(isinstance(findings, dict) and set(findings) == {"design", "proof", "code"},
            "design/proof/code findings fields required")
    for section in ("design", "proof", "code"):
        items = findings.get(section, []) if isinstance(findings, dict) else []
        require(isinstance(items, list), f"{section}: findings must be list")
        for f in items if isinstance(items, list) else []:
            if not isinstance(f, dict):
                errors.append(f"{section}: finding must be object")
                continue
            for key in ("id", "source_anchor", "game", "impact_zh", "impact_en", "limitations_zh", "limitations_en"):
                require(filled(f.get(key)), f"{section}: finding {key} missing")
            require(f.get("severity") in SEVERITIES, f"{section}: severity invalid")
            rep = f.get("repro", {})
            if not isinstance(rep, dict):
                rep = {}
            require(check_evidence(case, rep.get("source")) and valid_command(rep.get("command")) and
                    filled(rep.get("expected")) and filled(rep.get("actual")) and
                    rep.get("scope") in ("FULL_PARAMETERS", "REDUCED_INSTANCE", "IMPLEMENTATION_HARNESS"),
                    f"{section}: executable source, command, expected/actual and honest scope required")
            for record in f.get("evidence", []) if isinstance(f.get("evidence"), list) else []:
                require(check_evidence(case, record), f"{section}: finding evidence hash missing")
            require(isinstance(f.get("evidence"), list) and bool(f["evidence"]), f"{section}: run evidence required")
            stability = f.get("stability", {})
            if not isinstance(stability, dict):
                stability = {}
            kind = stability.get("kind")
            require(kind in MIN_RUNS and isinstance(stability.get("runs"), int) and
                    stability["runs"] >= MIN_RUNS.get(kind, 10**12) and
                    check_evidence(case, stability.get("evidence")),
                    f"{section}: repeated stability records required")
            if f.get("severity") in ("Severe", "High"):
                require(check_evidence(case, f.get("independent_check")),
                        f"{section}: independent second path required for Severe/High")
    hash_manifest = case / "evidence_hashes.json"
    if not hash_manifest.is_file() or hash_manifest.is_symlink():
        errors.append("evidence SHA-256 snapshot missing")
    else:
        try:
            snapshot = json.loads(hash_manifest.read_text(encoding="utf-8"))
            require(snapshot.get("algorithm") == "SHA-256" and snapshot.get("files") == collect(case),
                    "evidence SHA-256 snapshot differs from on-disk bytes")
        except (OSError, ValueError, json.JSONDecodeError, AttributeError):
            errors.append("invalid or unsafe evidence SHA-256 snapshot")
    # `review` is an optional record of a reviewer pass; it is NOT a FINAL gate.
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    try:
        case = args.manifest.resolve(strict=True).parent
        errors = validate(read_manifest(args.manifest), case, args.final)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        ap.error(str(exc))
    for error in errors:
        print("ERROR:", error)
    print("VALID FINAL (STRUCTURAL ONLY; NOT CRYPTOGRAPHIC CERTIFICATION)" if not errors and args.final
          else "VALID DRAFT" if not errors else "INVALID")
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
