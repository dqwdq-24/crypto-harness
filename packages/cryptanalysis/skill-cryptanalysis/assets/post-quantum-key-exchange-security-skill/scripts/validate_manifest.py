#!/usr/bin/env python3
"""Fail-closed PQKE case structure checks. Passing NEVER proves cryptographic security."""
import argparse
import json
import math
from pathlib import Path
from _common import AKE_ROUTES, KEM_ROUTES, MIN_RUNS, ROUTES, TRACKS, case_file, check_evidence, digest, read_manifest
from hash_evidence import collect


def filled(v):
    return isinstance(v, str) and bool(v.strip())


def argv(v):
    return isinstance(v, list) and bool(v) and all(filled(x) for x in v)


def distinct_evidence(*records):
    if not all(isinstance(x, dict) and filled(x.get("path")) and filled(x.get("sha256")) for x in records):
        return False
    return (len({x["path"] for x in records}) == len(records) and
            len({x["sha256"] for x in records}) == len(records))


def stability_valid(case: Path, ref, kind, runs):
    if (not isinstance(kind, str) or kind not in MIN_RUNS or not isinstance(runs, int) or
            isinstance(runs, bool) or runs < MIN_RUNS[kind] or not check_evidence(case, ref)):
        return False
    try:
        record = json.loads(case_file(case, ref["path"]).read_text(encoding="utf-8"))
        items = record.get("records")
        if record.get("kind") != kind or not isinstance(items, list) or len(items) < runs:
            return False
        chosen = items[:runs]
        seeds = [item.get("seed") for item in chosen]
        return (len(set(seeds)) == runs and all(filled(seed) for seed in seeds) and
                all(isinstance(item, dict) and argv(item.get("argv")) and
                    isinstance(item.get("log"), str) and
                    check_evidence(case, {"path": item["log"], "sha256": item.get("sha256")})
                    for item in chosen))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def valid_source(s):
    if not isinstance(s, dict) or not isinstance(s.get("path"), str):
        return False
    p = Path(s["path"])
    d = s.get("sha256")
    return (p.is_absolute() and p.is_file() and p.resolve() == p and not p.is_symlink()
            and isinstance(d, str) and len(d) == 64 and
            all(c in "0123456789abcdef" for c in d.lower()) and d == digest(p) and filled(s.get("anchor")))


def validate(m: dict, case: Path, final=False) -> list[str]:
    errors = []
    def need(ok, msg):
        if not ok:
            errors.append(msg)

    need(m.get("schema_version") == 1, "schema_version=1 required")
    a = m.get("algorithm", {})
    if not isinstance(a, dict):
        return errors + ["algorithm must be object"]
    route = a.get("route")
    need(route in ROUTES, "route must be KEM/AKE/HYBRID_KEM/HYBRID_AKE")
    sets = a.get("parameter_sets", [])
    need(isinstance(sets, list), "parameter_sets must be list")
    sets = sets if isinstance(sets, list) else []
    ids = [p.get("id") for p in sets if isinstance(p, dict)]
    good_ids = len(ids) == len(sets) and all(filled(x) for x in ids)
    need(good_ids and len(ids) == len(set(ids)) if good_ids else False,
         "parameter set identifiers must be nonempty and unique")
    if not final:
        return errors
    need(m.get("assessment_state") == "FINAL", "explicit FINAL requested only after assessment")
    need(filled(a.get("name")) and filled(a.get("version")) and filled(a.get("family")),
         "exact source-backed algorithm, version, relation family required")
    need(bool(sets), "at least one exact source-backed parameter set required")
    sources = m.get("sources")
    need(isinstance(sources, list) and bool(sources), "source files required")
    sources = sources if isinstance(sources, list) else []
    source_kinds = set()
    for i, src in enumerate(sources):
        need(valid_source(src), f"source {i}: actual file/hash and section or line anchor required")
        kind = src.get("kind") if isinstance(src, dict) else None
        need(kind in ("SPECIFICATION", "PARAMETERS", "PROOF", "IMPLEMENTATION", "KAT", "OTHER"),
             f"source {i}: typed inventory required")
        if isinstance(kind, str):
            source_kinds.add(kind)
    need("SPECIFICATION" in source_kinds, "actual specification source required")
    need(a.get("proof_claimed") is ("PROOF" in source_kinds) and
         a.get("has_implementation") is ("IMPLEMENTATION" in source_kinds),
         "proof/code applicability must match typed source inventory")
    game_claims = a.get("claimed_games")
    need(isinstance(game_claims, list) and bool(game_claims), "source-backed claimed games required")
    game_claims = game_claims if isinstance(game_claims, list) else []
    goals = a.get("security_goals")
    named_games = all(filled(g) for g in game_claims)
    need(named_games and isinstance(goals, list) and goals == game_claims and
         len(game_claims) == len(set(game_claims)) if named_games else False,
         "security_goals must exactly match unique claimed_games (no hidden claims)")
    if route in KEM_ROUTES:
        need(game_claims in (["IND-CPA"], ["IND-CCA"], ["IND-CPA", "IND-CCA"],
                             ["IND-CCA", "IND-CPA"]),
             "KEM requires supported IND-CPA/IND-CCA claim; source-defined other games stay DRAFT")
        if len(game_claims) == 2:
            need(filled(a.get("game_implication_source_anchor")),
                 "CPA implication from CCA needs identical source challenge distribution and premises")
    elif route in AKE_ROUTES:
        need("AKE_KEY_IND" in game_claims and set(game_claims) <=
             {"AKE_KEY_IND", "ENTITY_AUTHENTICATION", "FORWARD_SECRECY", "KCI"},
             "AKE requires explicitly claimed session goals")
        if "FORWARD_SECRECY" in game_claims:
            need(a.get("ephemeral_secret_erasure") is True,
                 "forward secrecy requires reviewed ephemeral secrecy and erasure model")
    hybrid = route in ("HYBRID_KEM", "HYBRID_AKE")
    components = a.get("hybrid_components", [])
    combiner = a.get("combiner", {})
    component_ids = []
    if hybrid:
        need(isinstance(components, list) and len(components) >= 2,
             "hybrid requires at least two versioned components")
        for c in components if isinstance(components, list) else []:
            if isinstance(c, dict):
                component_ids.append(c.get("id"))
                need(all(filled(c.get(x)) for x in ("id", "type", "version", "source_anchor")),
                     "hybrid component version/type/anchor required")
            else:
                errors.append("hybrid component must be object")
        need(len(component_ids) == len(set(component_ids)) if all(filled(i) for i in component_ids) else False,
             "hybrid component IDs must be unique")
        if not isinstance(combiner, dict):
            combiner = {}
        for key in ("kdf", "assumptions", "component_order_binding", "identity_role_binding",
                    "suite_version_binding", "pk_ct_binding", "transcript_binding", "source_anchor"):
            need(filled(combiner.get(key)), f"hybrid combiner {key} missing")
        negotiation = combiner.get("negotiation_mode")
        need(negotiation in ("NONE_FIXED_SUITE", "NEGOTIATED"),
             "hybrid suite negotiation model must be source-derived")
        if negotiation == "NONE_FIXED_SUITE":
            need(filled(combiner.get("fixed_suite_source_anchor")),
                 "fixed-suite hybrid requires source evidence of no negotiation")
        if negotiation == "NEGOTIATED":
            need(combiner.get("negotiation_authenticated") is True,
                 "hybrid negotiation downgrade path not excluded")
        need(combiner.get("silent_fallback_allowed") is False,
             "hybrid silent fallback path not excluded")
        if combiner.get("one_good_component_claimed") is True:
            need(filled(combiner.get("independence_assumption")) and
                 filled(combiner.get("composition_proof_anchor")),
                 "one-good-component claim requires specific independence and composition proof")
    tracks = m.get("priority_tracks", {})
    need(isinstance(tracks, dict) and set(tracks) == set(ids) if good_ids else False,
         "exactly three tracks per parameter set required")
    tracks = tracks if isinstance(tracks, dict) else {}
    correctness = m.get("correctness_dfr", {})
    need(isinstance(correctness, dict) and set(correctness) == set(ids) if good_ids else False,
         "correctness and DFR scope required per parameter set")
    correctness = correctness if isinstance(correctness, dict) else {}
    tools = m.get("tools", [])
    need(isinstance(tools, list), "tools must be list")
    tools = tools if isinstance(tools, list) else []
    all_campaigns = set()
    evidence_paths = set()
    for p in sets:
        if not isinstance(p, dict) or not filled(p.get("id")):
            continue
        pid = p["id"]
        need(filled(p.get("source_anchor")) and isinstance(p.get("parameters"), dict) and
             bool(p["parameters"]), f"{pid}: exact source-anchored parameter values required")
        mech = p.get("mechanism", {})
        if not isinstance(mech, dict):
            mech = {}
        required = ("keygen", "encap", "decap", "rejection", "kdf", "acceptance") if route in KEM_ROUTES else (
                    "keygen", "session", "transcript", "kdf", "acceptance", "authentication")
        for name in required:
            need(filled(mech.get(name)), f"{pid}: source-derived mechanism.{name} missing")
        if hybrid:
            need(filled(mech.get("combination")), f"{pid}: component combination equation missing")
        local_ids = set()
        expected = TRACKS.get(route, ())
        row = tracks.get(pid, {})
        need(isinstance(row, dict) and set(row) == set(expected), f"{pid}: wrong priority track route")
        row = row if isinstance(row, dict) else {}
        pk_target = None
        sess_target = None
        for track in expected:
            item = row.get(track, {})
            item = item if isinstance(item, dict) else {}
            need(item.get("status") == "COMPLETE", f"{pid}/{track}: PENDING or untested")
            campaigns = item.get("campaigns", [])
            need(isinstance(campaigns, list) and bool(campaigns), f"{pid}/{track}: executed campaign required")
            campaigns = campaigns if isinstance(campaigns, list) else []
            for c in campaigns:
                if not isinstance(c, dict):
                    errors.append(f"{pid}/{track}: campaign must be object")
                    continue
                cid, kind = c.get("id"), c.get("kind")
                need(filled(cid) and cid not in all_campaigns, f"{pid}/{track}: unique campaign ID required")
                if filled(cid):
                    all_campaigns.add(cid)
                    local_ids.add(cid)
                runs = c.get("runs")
                need(kind in MIN_RUNS and isinstance(runs, int) and not isinstance(runs, bool) and
                     runs >= MIN_RUNS.get(kind, 10**12), f"{pid}/{track}: insufficient repeated runs")
                if kind == "stochastic":
                    need(isinstance(c.get("independent_seeds"), int) and c["independent_seeds"] >= 30,
                         f"{pid}/{track}: missing independent seeds")
                need(c.get("status") == "COMPLETE" and c.get("scope") == "FULL_PARAMETERS" and
                     c.get("input_parameters") == p.get("parameters") and
                     c.get("outcome") in ("POSITIVE", "NEGATIVE") and
                     filled(c.get("source_anchor")) and argv(c.get("command")),
                     f"{pid}/{track}: full-parameter input, command, scope and outcome required")
                ev = c.get("evidence")
                need(check_evidence(case, ev), f"{pid}/{track}: hashed run log missing")
                need(stability_valid(case, c.get("stability_evidence"), kind, runs),
                     f"{pid}/{track}: repeated independent run/seed/log records missing")
                need(isinstance(c.get("exit_code"), int) and not isinstance(c.get("exit_code"), bool) and
                     filled(c.get("actual_result")) and filled(c.get("expected_result")),
                     f"{pid}/{track}: actual status and expected/observed predicate missing")
                if isinstance(ev, dict):
                    path = ev.get("path")
                    need(path not in evidence_paths, f"{pid}/{track}: reused log across tracks/campaigns")
                    evidence_paths.add(path)
                if c.get("outcome") == "POSITIVE":
                    predicate = c.get("success_predicate_evidence")
                    need(check_evidence(case, predicate) and
                         distinct_evidence(ev, c.get("stability_evidence"), predicate),
                         f"{pid}/{track}: distinct independently checked target-game predicate evidence required")
            game = item.get("game", {})
            game = game if isinstance(game, dict) else {}
            if track != "SECURITY_STRENGTH":
                target = game.get("target_public_key") if route in KEM_ROUTES else game.get("target_session")
                need(check_evidence(case, target) and check_evidence(case, game.get("target_issuance_evidence")) and
                     game.get("target_origin") == "INDEPENDENT_FIXED_CHALLENGE",
                     f"{pid}/{track}: independent fixed target key/session provenance required")
                digest_target = target.get("sha256") if isinstance(target, dict) else None
                if route in KEM_ROUTES:
                    need(pk_target in (None, digest_target), f"{pid}: track targets different public keys")
                    pk_target = digest_target
                else:
                    need(sess_target in (None, digest_target), f"{pid}: track targets different sessions")
                    sess_target = digest_target
                source_ref = game.get("target_source", {})
                need(isinstance(source_ref, dict) and any(isinstance(s, dict) and
                     source_ref.get("path") == s.get("path") and source_ref.get("sha256") == s.get("sha256")
                     for s in sources) and filled(game.get("target_source_anchor")),
                     f"{pid}/{track}: original target implementation source link required")
                need(argv(game.get("target_command")) and check_evidence(case, game.get("predicate_evidence")) and
                     distinct_evidence(target, game.get("target_issuance_evidence"),
                                       game.get("predicate_evidence")),
                     f"{pid}/{track}: actual target command and separate issuance/predicate evidence required")
                if route in KEM_ROUTES:
                    need(game.get("type") == ("KEY_RECOVERY" if track == "KEY_RECOVERY" else
                                                "IND-CCA" if "IND-CCA" in game_claims else "IND-CPA"),
                         f"{pid}/{track}: target KEM game mismatch")
                    if track == "CHALLENGE_ATTACK":
                        need(check_evidence(case, game.get("challenge_ciphertext")) and
                             check_evidence(case, game.get("challenge_issuance_evidence")) and
                             distinct_evidence(game.get("challenge_ciphertext"),
                                               game.get("challenge_issuance_evidence"),
                                               game.get("target_issuance_evidence")),
                             f"{pid}: separate fixed challenge ciphertext and issuance required")
                        need(filled(game.get("decap_failure_behavior")),
                             f"{pid}: failure oracle behavior not specified")
                        if "IND-CCA" in game_claims:
                            policy = game.get("challenge_query_policy")
                            need(game.get("oracle_model") == "DECAPS_RESTRICTED" and
                                 policy in ("EXACT_BYTES_FORBIDDEN", "SOURCE_DEFINED_EQUIVALENCE_FORBIDDEN"),
                                 f"{pid}: IND-CCA challenge decapsulation restriction missing or overbroad")
                            if policy == "SOURCE_DEFINED_EQUIVALENCE_FORBIDDEN":
                                need(filled(game.get("equivalence_rule")) and
                                     filled(game.get("equivalence_source_anchor")) and
                                     check_evidence(case, game.get("equivalence_evidence")),
                                     f"{pid}: exact source-defined equivalence rule and evidence missing")
                        elif "IND-CPA" in game_claims:
                            need(game.get("oracle_model") == "NONE",
                                 f"{pid}: IND-CPA does not grant decapsulation oracle")
                else:
                    need(game.get("type") == ("SESSION_KEY_RECOVERY" if track == "SESSION_KEY_RECOVERY" else "SESSION_ATTACK"),
                         f"{pid}/{track}: AKE game mismatch")
                    if track == "SESSION_ATTACK":
                        need(game.get("test_only_fresh") is True and
                             game.get("partner_reveal_allowed") is False and
                             check_evidence(case, game.get("freshness_evidence")),
                             f"{pid}: Test must be fresh; partner Reveal forbidden")
                        claimed = set(game_claims)
                        need(set(game.get("covered_goals", [])) == claimed,
                             f"{pid}: all claimed AKE authentication/FS/KCI goals require campaigns")
                        covered = {c.get("game_goal") for c in campaigns if isinstance(c, dict)}
                        need(claimed <= covered, f"{pid}: separate campaign for each claimed AKE goal")
                        for goal in claimed:
                            applicable = [c for c in campaigns if isinstance(c, dict) and c.get("game_goal") == goal]
                            need(any(filled(c.get("goal_source_anchor")) and
                                     check_evidence(case, c.get("goal_predicate_evidence")) and
                                     distinct_evidence(c.get("evidence"), c.get("stability_evidence"),
                                                       c.get("goal_predicate_evidence"))
                                     for c in applicable),
                                 f"{pid}: {goal} lacks its own source-anchored game predicate evidence")
            if track == "SECURITY_STRENGTH":
                targets = set(component_ids) if hybrid else {"WHOLE_SCHEME"}
                for target_component in targets:
                    matches = [t for t in tools if isinstance(t, dict) and
                               t.get("kind") in ("EXTERNAL_ATTACK_ESTIMATOR", "SELF_AUTHORED_ESTIMATOR") and
                               t.get("parameter_id") == pid and t.get("component_id") == target_component]
                    need(bool(matches), f"{pid}/{target_component}: applicable estimator missing (external or self-authored)")
                    for t in matches:
                        for field in ("name", "version", "commit", "tool_origin", "attack_objective",
                                      "model", "quantum_model", "cost_unit", "source_anchor"):
                            need(filled(t.get(field)), f"{pid}/{target_component}: estimator {field} missing")
                        if t.get("kind") == "EXTERNAL_ATTACK_ESTIMATOR":
                            need(t.get("independent") is True and argv(t.get("command")) and
                                 t.get("input_parameters") == p.get("parameters") and
                                 t.get("status") == "EXECUTED" and t.get("exit_code") == 0 and
                                 isinstance(t.get("runs"), int) and not isinstance(t.get("runs"), bool) and
                                 t["runs"] >= 2 and
                                 stability_valid(case, t.get("stability_evidence"), "estimator", t["runs"]),
                                 f"{pid}/{target_component}: executed repeated independent estimator and exact inputs required")
                        else:
                            need(t.get("independent") is False and argv(t.get("command")) and
                                 t.get("input_parameters") == p.get("parameters") and
                                 t.get("status") == "EXECUTED" and t.get("exit_code") == 0 and
                                 isinstance(t.get("runs"), int) and not isinstance(t.get("runs"), bool) and
                                 t["runs"] >= 2 and
                                 stability_valid(case, t.get("stability_evidence"), "estimator", t["runs"]),
                                 f"{pid}/{target_component}: self-authored estimator must be labeled independent=false with executed exact inputs")
                        for field in ("classical_bits", "quantum_bits", "memory_bits"):
                            v = t.get(field)
                            need(isinstance(v, (int, float)) and not isinstance(v, bool) and
                                 math.isfinite(v) and v > 0, f"{pid}/{target_component}: {field} missing")
                        prob = t.get("success_probability")
                        need(isinstance(prob, (int, float)) and not isinstance(prob, bool) and
                             math.isfinite(prob) and 0 < prob <= 1,
                             f"{pid}/{target_component}: success probability missing")
                        main_log, cross_log = t.get("evidence"), t.get("cross_check_evidence")
                        distinct_logs = (isinstance(main_log, dict) and isinstance(cross_log, dict) and
                                         check_evidence(case, main_log) and check_evidence(case, cross_log) and
                                         main_log.get("path") != cross_log.get("path") and
                                         main_log.get("sha256") != cross_log.get("sha256"))
                        need(distinct_logs,
                             f"{pid}/{target_component}: distinct independent/cross-check estimator logs required")
                if hybrid:
                    need(check_evidence(case, item.get("composition_analysis")),
                         f"{pid}: hybrid composition analysis required; never add bit strengths")
        sm = p.get("session_model", {})
        if route in AKE_ROUTES:
            sm = sm if isinstance(sm, dict) else {}
            for key in ("model", "roles", "sid_partnering", "freshness", "send_execute",
                        "reveal", "corrupt", "test", "authentication", "transcript_binding",
                        "source_anchor"):
                need(filled(sm.get(key)), f"{pid}: AKE session model {key} missing")
            need(sm.get("test_partner_reveal_allowed") is False,
                 f"{pid}: partner Reveal incorrectly permitted for Test")
            if "FORWARD_SECRECY" in game_claims:
                need(sm.get("post_completion_corrupt_allowed") is True,
                     f"{pid}: FS not tested under post-completion corruption")
            if "KCI" in game_claims:
                need(filled(sm.get("kci_corruption_schedule")), f"{pid}: KCI corruption model missing")
            if "ENTITY_AUTHENTICATION" in game_claims:
                need(sm.get("authentication") != "NONE",
                     f"{pid}: unauthenticated exchange cannot claim entity authentication")
        quality = correctness.get(pid, {})
        quality = quality if isinstance(quality, dict) else {}
        need(quality.get("status") == "COMPLETE" and filled(quality.get("source_anchor")) and
             quality.get("input_parameters") == p.get("parameters") and
             argv(quality.get("command")) and
             check_evidence(case, quality.get("honest_evidence")) and
             check_evidence(case, quality.get("adversarial_evidence")) and
             filled(quality.get("failure_observability")) and filled(quality.get("bound_method")) and
             filled(quality.get("honest_distribution")) and filled(quality.get("per_key_analysis")) and
             filled(quality.get("mean_analysis")),
             f"{pid}: honest/adversarial correctness, failure and DFR coverage required")
        n, keys, failures = (quality.get(x) for x in ("honest_trials", "distinct_keys", "observed_failures"))
        counts_ok = all(isinstance(x, int) and not isinstance(x, bool) for x in (n, keys, failures))
        seeds = quality.get("independent_seeds")
        need(counts_ok and n >= 30 and keys >= 2 and 0 <= failures <= n and
             isinstance(seeds, int) and not isinstance(seeds, bool) and seeds >= 30,
             f"{pid}: honest trial/key/failure counts missing or inconsistent")
        if route in AKE_ROUTES:
            need(check_evidence(case, quality.get("agreement_evidence")),
                 f"{pid}: accepted partner agreement evidence missing")
        if quality.get("claim") == "EMPIRICAL_BOUNDED":
            upper = quality.get("confidence_upper_bound")
            need(isinstance(upper, (int, float)) and not isinstance(upper, bool) and
                 math.isfinite(upper) and 0 < upper <= 1,
                 f"{pid}: finite sampling cannot establish DFR zero")
        need(quality.get("claim") in ("EMPIRICAL_BOUNDED", "THEORETICALLY_BOUNDED", "ZERO_PROVEN"),
             f"{pid}: DFR claim type must be explicit; finite KAT never proves zero")
        if quality.get("claim") in ("THEORETICALLY_BOUNDED", "ZERO_PROVEN"):
            need(check_evidence(case, quality.get("proof_evidence")) and
                 any(isinstance(t, dict) and t.get("kind") == "FORMAL_PROOF" and
                     check_evidence(case, t.get("evidence")) for t in tools),
                 f"{pid}: mathematical DFR bound requires target-specific formal evidence")
        catalog = p.get("attack_catalog", [])
        need(isinstance(catalog, list) and bool(catalog), f"{pid}: source-backed attack applicability required")
        for h in catalog if isinstance(catalog, list) else []:
            if not isinstance(h, dict):
                errors.append(f"{pid}: invalid attack hypothesis")
                continue
            need(filled(h.get("name")) and filled(h.get("source_anchor")) and
                 h.get("applicability") in ("APPLICABLE", "NOT_APPLICABLE"),
                 f"{pid}: attack disposition/source missing")
            if h.get("applicability") == "APPLICABLE":
                refs = h.get("campaign_ids", [])
                need(isinstance(refs, list) and bool(refs) and all(r in local_ids for r in refs),
                     f"{pid}: applicable attack without in-scope campaign")
            elif h.get("applicability") == "NOT_APPLICABLE":
                need(filled(h.get("reason")), f"{pid}: exclusion requires source-based reason")
    coverage = m.get("coverage", {})
    coverage = coverage if isinstance(coverage, dict) else {}
    need(coverage.get("design") == "COMPLETE", "design coverage incomplete")
    for dimension, key, kind in (("proof", "proof_claimed", "FORMAL_PROOF"),
                                 ("code", "has_implementation", "IMPLEMENTATION_AUDIT")):
        claimed = a.get(key) is True
        if not claimed:
            need(filled(a.get(dimension + "_absence_reason")),
                 f"{dimension}: source-backed absence reason required")
        need(coverage.get(dimension) == ("COMPLETE" if claimed else "NOT_APPLICABLE"),
             f"{dimension}: source-justified COMPLETE/NOT_APPLICABLE required")
        if claimed:
            entries = [t for t in tools if isinstance(t, dict) and t.get("kind") == kind]
            need(bool(entries), f"{dimension}: missing executed scheme-specific tool")
            for t in entries:
                run_kind = "formal" if dimension == "proof" else "fuzzing" if t.get("capability") == "FUZZ" else "deterministic"
                need(t.get("scheme_specific") is True and filled(t.get("source_anchor")) and
                     t.get("source_sha256") in [s.get("sha256") for s in sources if isinstance(s, dict)] and
                     argv(t.get("command")) and t.get("status") == "EXECUTED" and
                     t.get("exit_code") == 0 and check_evidence(case, t.get("evidence")) and
                     stability_valid(case, t.get("stability_evidence"), run_kind, t.get("runs")),
                     f"{dimension}: pinned source, actual command and independently repeated hashed tool run required")
            if dimension == "proof":
                need(any(filled(t.get("obligation")) and isinstance(t.get("runs"), int) and
                         t["runs"] >= 2 for t in entries),
                     "proof: exact game/combiner obligations need repeated checker executions")
            else:
                caps = {t.get("capability") for t in entries if isinstance(t.get("capability"), str)}
                need({"BUILD_KAT", "STATIC", "SANITIZER", "DYNAMIC", "FUZZ", "REFERENCE_DIFFERENTIAL"} <= caps,
                     "code: build/KAT, static, sanitizer, dynamic, fuzz and differential required")
                need(any(t.get("capability") == "FUZZ" and isinstance(t.get("runs"), int) and
                         t["runs"] >= 3 for t in entries), "code: three independent fuzz rounds required")
                paths = [t.get("evidence", {}).get("path") for t in entries if isinstance(t.get("evidence"), dict)]
                need(len(paths) == len(set(paths)), "code: reused audit evidence")
    findings = m.get("findings", {})
    need(isinstance(findings, dict) and set(findings) == {"design", "proof", "code"},
         "findings must separate design/proof/code")
    findings = findings if isinstance(findings, dict) else {}
    finding_ids = set()
    for dimension in ("design", "proof", "code"):
        entries = findings.get(dimension, [])
        need(isinstance(entries, list), f"{dimension}: findings list required")
        for f in entries if isinstance(entries, list) else []:
            if not isinstance(f, dict):
                errors.append(f"{dimension}: finding must be object")
                continue
            fid = f.get("id")
            need(filled(fid) and fid not in finding_ids, f"{dimension}: unique finding id required")
            if filled(fid):
                finding_ids.add(fid)
            for key in ("source_anchor", "game", "impact_zh", "impact_en", "limitations_zh", "limitations_en"):
                need(filled(f.get(key)), f"{dimension}: finding {key} missing")
            need(f.get("severity") in ("Severe", "High", "Medium", "Low"),
                 f"{dimension}: invalid severity")
            repro = f.get("repro", {})
            repro = repro if isinstance(repro, dict) else {}
            need(check_evidence(case, repro.get("source")) and argv(repro.get("command")) and
                 filled(repro.get("expected")) and filled(repro.get("actual")) and
                 repro.get("scope") in ("FULL_PARAMETERS", "REDUCED_INSTANCE", "IMPLEMENTATION_HARNESS",
                                        "ESTIMATOR_REPRODUCTION", "FORMAL_MODEL") and
                 check_evidence(case, f.get("evidence")),
                 f"{dimension}: runnable reproduction, honest scope and actual output required")
            if check_evidence(case, repro.get("source")):
                try:
                    path = case_file(case, repro["source"]["path"])
                    need(path.stat().st_size <= 262144 and bool(path.read_text(encoding="utf-8").strip()),
                         f"{dimension}: reproduction source must be nonempty UTF-8 and <=256 KiB for inline reporting")
                except (OSError, ValueError, UnicodeError):
                    errors.append(f"{dimension}: unsafe/unreadable reproduction source")
            if repro.get("scope") == "FORMAL_MODEL":
                need(dimension == "proof", "formal-model result must be a proof finding, not full-parameter break")
            if repro.get("scope") == "ESTIMATOR_REPRODUCTION":
                need(dimension == "design", "estimator reproduction belongs to design, not target-game success")
            stability = f.get("stability", {})
            stability = stability if isinstance(stability, dict) else {}
            k = stability.get("kind")
            runs = stability.get("runs")
            need(stability_valid(case, stability.get("evidence"), k, runs),
                 f"{dimension}: finding repeated-run evidence missing")
            if f.get("severity") in ("Severe", "High"):
                need(check_evidence(case, f.get("independent_check")),
                     f"{dimension}: high-severity finding needs independent cross-check")
    snapshot = case / "evidence_hashes.json"
    if not snapshot.is_file() or snapshot.is_symlink():
        errors.append("evidence SHA-256 snapshot missing")
    else:
        try:
            record = json.loads(snapshot.read_text(encoding="utf-8"))
            need(record.get("algorithm") == "SHA-256" and record.get("files") == collect(case),
                 "evidence bytes differ from SHA-256 snapshot")
        except (OSError, ValueError, TypeError, AttributeError):
            errors.append("invalid or unsafe evidence SHA-256 snapshot")
    # `review` is an optional record of a reviewer pass; it is NOT a FINAL gate.
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    try:
        p = args.manifest.resolve(strict=True)
        errors = validate(read_manifest(p), p.parent, final=args.final)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        ap.error(str(exc))
    for e in errors:
        print("ERROR:", e)
    print("VALID FINAL (STRUCTURE ONLY; NOT CRYPTOGRAPHIC CERTIFICATION)" if not errors and args.final
          else "VALID DRAFT" if not errors else "INVALID")
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
