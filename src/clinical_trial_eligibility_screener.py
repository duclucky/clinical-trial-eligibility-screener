# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
import typing
from dataclasses import dataclass

# Evaluates whether an anonymized patient profile qualifies for a specific clinical trial based on provided criteria.


@allow_storage
@dataclass
class Ruling:
    subject_key: str
    patient_profile: str
    trial_criteria: str
    verdict: str
    confidence: bigint
    reason: str


class Contract(gl.Contract):
    rulings: TreeMap[str, Ruling]
    subject_history: TreeMap[str, str]
    next_id: bigint

    def __init__(self):
        self.next_id = bigint(0)

    @gl.public.view
    def get_count(self) -> int:
        return int(self.next_id)

    @gl.public.view
    def get_ruling(self, ruling_id: str) -> str:
        if ruling_id not in self.rulings:
            return "{}"
        r = self.rulings[ruling_id]
        return json.dumps({
            "subject_key": r.subject_key,
            "patient_profile": r.patient_profile,
            "trial_criteria": r.trial_criteria,
            "verdict": r.verdict,
            "confidence": int(r.confidence),
            "reason": r.reason
        })

    @gl.public.view
    def get_all(self) -> str:
        res = []
        for i in range(int(self.next_id)):
            r_id = str(i)
            if r_id in self.rulings:
                r = self.rulings[r_id]
                res.append({
                    "id": r_id,
                    "subject_key": r.subject_key,
                    "verdict": r.verdict
                })
        return json.dumps(res)

    @gl.public.view
    def get_subject_history(self, subject_key: str) -> str:
        k = " ".join(subject_key.split())[:120]
        if k not in self.subject_history:
            return "[]"
        try:
            history = json.loads(self.subject_history[k])
        except Exception:
            history = []
        res = []
        for r_id in history:
            if r_id in self.rulings:
                r = self.rulings[r_id]
                res.append({
                    "id": r_id,
                    "verdict": r.verdict,
                    "confidence": int(r.confidence),
                    "reason": r.reason
                })
        return json.dumps(res)

    @gl.public.write
    def screen(self, patient_profile_text: str, trial_criteria_text: str) -> None:
        if not patient_profile_text or not patient_profile_text.strip():
            raise gl.vm.UserError("patient_profile_text must not be empty")
        if not trial_criteria_text or not trial_criteria_text.strip():
            raise gl.vm.UserError("trial_criteria_text must not be empty")

        p_prof = patient_profile_text.strip()[:6000]
        t_crit = trial_criteria_text.strip()[:6000]

        base_str = " ".join(patient_profile_text.split())
        subject_key = base_str[:120]

        def leader_fn():
            prompt = f"""You are an independent clinical-trial eligibility reviewer (not a doctor giving medical advice, only checking stated criteria against stated profile).

PATIENT PROFILE:
{p_prof}

TRIAL CRITERIA:
{t_crit}

Evaluate if the patient meets the trial criteria. If the profile is missing data needed to decide a criterion, the verdict must be NEEDS_REVIEW.
Verdict vocabulary:
- ELIGIBLE: Patient clearly meets all criteria.
- INELIGIBLE: Patient clearly fails at least one criterion.
- NEEDS_REVIEW: Missing information makes it impossible to fully evaluate eligibility.

Respond ONLY as JSON exactly shaped like this:
{{"verdict":"ELIGIBLE"|"INELIGIBLE"|"NEEDS_REVIEW","confidence":<0-100>,"reason":"<=2 sentences>"}}"""
            
            res_raw = gl.nondet.exec_prompt(prompt)
            if isinstance(res_raw, dict):
                res = res_raw
            else:
                try:
                    clean_raw = str(res_raw).strip()
                    if clean_raw.startswith("```json"): clean_raw = clean_raw[7:]
                    elif clean_raw.startswith("```"): clean_raw = clean_raw[3:]
                    if clean_raw.endswith("```"): clean_raw = clean_raw[:-3]
                    res = json.loads(clean_raw.strip())
                except Exception:
                    res = {}
            
            v_raw = str(res.get("verdict", "")).upper()
            if v_raw.startswith("E"):
                verdict = "ELIGIBLE"
            elif v_raw.startswith("I"):
                verdict = "INELIGIBLE"
            else:
                verdict = "NEEDS_REVIEW"
                
            conf = max(0, min(100, int(res.get("confidence") or 0)))
            reason = str(res.get("reason", ""))[:400]
            
            return json.dumps({
                "verdict": verdict,
                "confidence": conf,
                "reason": reason
            }, sort_keys=True)

        def validator_fn(leader_res: typing.Any) -> bool:
            if isinstance(leader_res, str):
                leader_str = leader_res
            elif hasattr(leader_res, "calldata"):
                leader_str = leader_res.calldata
            elif isinstance(leader_res, dict):
                leader_str = json.dumps(leader_res)
            else:
                return False

            try:
                leader = json.loads(leader_str)
            except Exception:
                return False
            
            mine_raw = leader_fn()
            try:
                mine = json.loads(mine_raw)
            except Exception:
                return False
                
            if leader.get("verdict") != mine.get("verdict"):
                return False
                
            def band(c):
                if c < 35: return 0
                if c < 80: return 1
                return 2
                
            return band(leader.get("confidence", 0)) == band(mine.get("confidence", 0))

        raw = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        payload = json.loads(raw)
        
        ruling_id = str(self.next_id)
        
        self.rulings[ruling_id] = Ruling(
            subject_key=subject_key,
            patient_profile=p_prof,
            trial_criteria=t_crit,
            verdict=payload["verdict"],
            confidence=bigint(payload["confidence"]),
            reason=payload["reason"]
        )
        
        if subject_key not in self.subject_history:
            self.subject_history[subject_key] = json.dumps([ruling_id])
        else:
            try:
                hist = json.loads(self.subject_history[subject_key])
            except Exception:
                hist = []
            hist.append(ruling_id)
            self.subject_history[subject_key] = json.dumps(hist)
        
        self.next_id += bigint(1)
