# Clinical Trial Eligibility Screener

## 1. What this primitive does and the problem it solves
The `ClinicalTrialEligibilityScreener` is an intelligent contract designed to evaluate patient profiles against clinical trial inclusion/exclusion criteria. In the medical field, screening patients for clinical trials is traditionally a manual, time-consuming process fraught with subjective interpretation of unstructured medical records. This contract acts as an automated, decentralized screener. It accepts a raw, unstructured patient profile and a set of trial criteria, and uses LLMs to determine if the patient is `ELIGIBLE`, `INELIGIBLE`, or if the profile `NEEDS_REVIEW` due to missing critical information. By doing this on-chain, it creates an immutable, append-only audit trail of screening decisions for every patient subject, ensuring that the process is transparent, verifiable, and tamper-proof.

## 2. How Consensus / The Validator Works
This contract utilizes GenLayer's Optimistic Democracy via a highly custom validator. Crucially, the validator checks the **MEANING** of the verdict, not just the format of the JSON output. 

When evaluating a patient:
1. The **leader** validator queries its LLM to extract the verdict, a confidence score (0-100), and a brief reasoning.
2. The **independent validators** independently re-run the exact same prompt with their own LLMs.
3. The custom `validator_fn` enforces that consensus is only reached if:
   - Both the leader and the independent validator arrive at the exact same conclusion (e.g., both say `ELIGIBLE`).
   - Both validators fall within the same **confidence band**. The confidence bands are rigidly defined as:
     - Band 0: Confidence < 35 (Low confidence / Ambiguous)
     - Band 1: 35 <= Confidence < 80 (Moderate confidence)
     - Band 2: Confidence >= 80 (High confidence)

This guarantees that validators cannot reach consensus if they conceptually disagree on the eligibility or the certainty of the decision, preventing false consensus on poorly structured or ambiguous patient profiles. If a profile is unparseable or lacks sufficient data, the system falls back to `NEEDS_REVIEW` and safely records the ambiguity.

## 3. Why it is reusable across many problems
The screener is built as a generalized eligibility primitive rather than being hardcoded to one specific medical condition. It does not contain any hardcoded logic for diabetes, cancer, or age limits. Instead, it accepts any arbitrary textual criteria and any arbitrary patient profile. 

This makes the contract highly reusable for:
- **Insurance Claim Pre-authorization:** Checking if a patient's medical history meets the criteria for a specific procedure's coverage.
- **Grant Application Screening:** Evaluating if a researcher's proposal profile meets the strict criteria of a scientific grant.
- **Visa/Immigration Check:** Reviewing if an applicant's stated profile satisfies the stated criteria for a specific visa class.

Because the contract relies on an append-only history mapped to a stable `subject_key`, it is perfect for any domain requiring continuous monitoring of evolving subjects against fixed requirements.

## 4. Usage Example

```python
from genlayer_py.client import GenLayerClient
from eth_account import Account

client = GenLayerClient("https://testnet.genlayer.com/api")
contract_address = "0xYourDeployedContractAddress"

account = Account.from_key("0xYourPrivateKey")

# 1. Screen a new patient profile against criteria
client.write_contract(
    to_address=contract_address,
    function_name="screen",
    args=[
        "Patient is a 45 yo male with type 2 diabetes and a history of hypertension.",
        "Must be >18 yo with type 2 diabetes. Must NOT have hypertension."
    ],
    account=account
)

# 2. Retrieve the append-only history of rulings for this patient
history_json = client.read_contract(
    to_address=contract_address,
    function_name="get_subject_history",
    args=["Patient is a 45 yo male with type 2 diabetes and a history of hypertension."]
)

print(history_json)
# Returns a JSON array showing the verdict (e.g., INELIGIBLE) and confidence.
```

## 5. Deployment
- **Contract Address:** `0x10574399D5dc851cD93AC2B390c5BfbD72C71BC7`
- **Network:** `studionet`

### Real Example Call
**Input:**
```python
contract.screen(
    patient_profile_text="Patient is a 45 yo male with type 2 diabetes.",
    trial_criteria_text="Must be >18 yo with type 2 diabetes."
)
```
**Expected / Real Output from get_subject_history():**
```json
[
  {
    "id": "0",
    "verdict": "ELIGIBLE",
    "confidence": 100,
    "reason": "The patient is 45 years old (>18) and has type 2 diabetes, which satisfies all explicitly stated trial criteria."
  }
]
```
