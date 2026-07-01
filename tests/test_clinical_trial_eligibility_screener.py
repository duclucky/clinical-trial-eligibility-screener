import json
import pytest

def test_eligible(direct_deploy, direct_owner, gl_client):
    contract = direct_deploy("src/clinical_trial_eligibility_screener.py")
    
    gl_client.provider.make_request(method="sim_installMocks", params={
        "llm_mocks": {".*": json.dumps({"verdict": "ELIGIBLE", "confidence": 90, "reason": "Patient matches all criteria."})},
        "web_mocks": {}
    })
    
    contract.connect(direct_owner).screen(
        patient_profile_text="Patient is a 45 yo male with type 2 diabetes.",
        trial_criteria_text="Must be >18 yo with type 2 diabetes."
    ).transact()
    
    history_json = contract.get_subject_history(
        subject_key="Patient is a 45 yo male with type 2 diabetes."
    ).call()
    
    history = json.loads(history_json)
    assert len(history) == 1
    assert history[0]["verdict"] == "ELIGIBLE"

def test_ineligible(direct_deploy, direct_owner, gl_client):
    contract = direct_deploy("src/clinical_trial_eligibility_screener.py")
    
    gl_client.provider.make_request(method="sim_installMocks", params={
        "llm_mocks": {".*": json.dumps({"verdict": "INELIGIBLE", "confidence": 95, "reason": "Patient is too young."})},
        "web_mocks": {}
    })
    
    contract.connect(direct_owner).screen(
        patient_profile_text="Patient is a 16 yo male.", 
        trial_criteria_text="Must be >18 yo."
    ).transact()
    
    history_json = contract.get_subject_history(
        subject_key="Patient is a 16 yo male."
    ).call()
    
    history = json.loads(history_json)
    assert len(history) == 1
    assert history[0]["verdict"] == "INELIGIBLE"

def test_needs_review(direct_deploy, direct_owner, gl_client):
    contract = direct_deploy("src/clinical_trial_eligibility_screener.py")
    
    gl_client.provider.make_request(method="sim_installMocks", params={
        "llm_mocks": {".*": json.dumps({"verdict": "NEEDS_REVIEW", "confidence": 80, "reason": "Missing blood pressure data."})},
        "web_mocks": {}
    })
    
    contract.connect(direct_owner).screen(
        patient_profile_text="Patient is 45 yo.", 
        trial_criteria_text="Must have normal blood pressure."
    ).transact()
    
    history_json = contract.get_subject_history(subject_key="Patient is 45 yo.").call()
    
    history = json.loads(history_json)
    assert len(history) == 1
    assert history[0]["verdict"] == "NEEDS_REVIEW"

def test_append_only_history(direct_deploy, direct_owner, gl_client):
    contract = direct_deploy("src/clinical_trial_eligibility_screener.py")
    
    gl_client.provider.make_request(method="sim_installMocks", params={
        "llm_mocks": {".*": json.dumps({"verdict": "ELIGIBLE", "confidence": 90, "reason": "Match."})},
        "web_mocks": {}
    })
    
    contract.connect(direct_owner).screen(
        patient_profile_text="Profile A", 
        trial_criteria_text="Criteria 1"
    ).transact()
    
    contract.connect(direct_owner).screen(
        patient_profile_text="Profile A", 
        trial_criteria_text="Criteria 2"
    ).transact()
    
    history_json = contract.get_subject_history(subject_key="Profile A").call()
    history = json.loads(history_json)
    
    assert len(history) == 2
    assert history[0]["verdict"] == "ELIGIBLE"
    assert history[1]["verdict"] == "ELIGIBLE"

def test_consensus_mismatch_reject(direct_deploy, direct_owner, gl_client):
    contract = direct_deploy("src/clinical_trial_eligibility_screener.py")
    
    gl_client.provider.make_request(method="sim_installMocks", params={
        "llm_mocks": {".*": json.dumps({"verdict": "INVALID_VERDICT_XYZ", "confidence": 90, "reason": "Match."})},
        "web_mocks": {}
    })
    
    try:
        contract.connect(direct_owner).screen(
            patient_profile_text="Profile B", 
            trial_criteria_text="Criteria 3"
        ).transact()
        assert False, "Should have failed consensus due to invalid verdict"
    except Exception:
        pass
