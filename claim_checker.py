# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import json
import typing


def _fetch_text(url: str) -> str:
    """Fetch readable text: rendered page first, raw GET as fallback."""
    try:
        rendered = gl.nondet.web.render(url, mode="text")
        if rendered and len(str(rendered).strip()) > 200:
            return str(rendered)[:6000]
    except Exception:
        pass
    try:
        return gl.nondet.web.get(url).body.decode("utf-8")[:6000]
    except Exception:
        return ""


class ClaimChecker(gl.Contract):
    """On-chain fact-check registry judged by AI validators.

    Anyone submits a claim plus a source URL. Validators fetch the source,
    independently judge the claim, and must agree on the verdict field and
    the confidence bucket (partial-field matching with numeric tolerance)
    before the verdict is stored. Each submitter accumulates a public
    track record of how their claims fared.
    """

    claim_count: u256
    claims: TreeMap[u256, str]  # id -> claim text
    sources: TreeMap[u256, str]  # id -> source url
    submitters: TreeMap[u256, Address]
    verdicts: TreeMap[u256, str]  # TRUE / FALSE / MISLEADING / UNVERIFIABLE
    confidences: TreeMap[u256, u256]  # 0..100
    explanations: TreeMap[u256, str]
    checked: TreeMap[u256, bool]
    submitter_true: TreeMap[Address, u256]
    submitter_false: TreeMap[Address, u256]
    submitter_total: TreeMap[Address, u256]

    def __init__(self):
        self.claim_count = u256(0)

    @gl.public.write
    def submit_claim(self, claim: str, source_url: str) -> u256:
        if len(claim.strip()) < 10:
            raise gl.vm.UserError("[EXPECTED] claim too short")
        if not source_url.startswith("http"):
            raise gl.vm.UserError("[EXPECTED] source_url must be an http(s) URL")
        claim_id = self.claim_count
        self.claims[claim_id] = claim[:1000]
        self.sources[claim_id] = source_url[:500]
        self.submitters[claim_id] = gl.message.sender_address
        self.verdicts[claim_id] = ""
        self.confidences[claim_id] = u256(0)
        self.explanations[claim_id] = ""
        self.checked[claim_id] = False
        self.claim_count = claim_id + u256(1)
        sender = gl.message.sender_address
        self.submitter_total[sender] = self.submitter_total.get(sender, u256(0)) + u256(1)
        return claim_id

    @gl.public.write
    def check_claim(self, claim_id: u256) -> None:
        if claim_id >= self.claim_count:
            raise gl.vm.UserError("[EXPECTED] unknown claim id")
        if self.checked.get(claim_id, False):
            raise gl.vm.UserError("[EXPECTED] claim already checked")
        claim = self.claims[claim_id]
        source_url = self.sources[claim_id]

        def leader_fn() -> typing.Any:
            source_text = _fetch_text(source_url)
            prompt = f"""You are a fact-checker. Judge the claim ONLY against the source text below. If the source does not address the claim, answer UNVERIFIABLE.

Claim: {claim}

Source ({source_url}):
{source_text}

Respond with ONLY this JSON, no other text:
{{"verdict": "TRUE" or "FALSE" or "MISLEADING" or "UNVERIFIABLE", "confidence": integer 0-100, "explanation": "one or two sentences citing the source"}}
"""
            raw = gl.nondet.exec_prompt(prompt)
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            data = json.loads(cleaned)
            verdict = str(data.get("verdict", "UNVERIFIABLE")).upper()
            if verdict not in ("TRUE", "FALSE", "MISLEADING", "UNVERIFIABLE"):
                verdict = "UNVERIFIABLE"
            try:
                confidence = int(data.get("confidence", 0))
            except Exception:
                confidence = 0
            confidence = max(0, min(100, confidence))
            return {
                "verdict": verdict,
                "confidence": confidence,
                "explanation": str(data.get("explanation", ""))[:500],
            }

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            leader_data = leader_result.calldata
            validator_data = leader_fn()
            # Verdict must match exactly; confidence within a 25-point bucket tolerance.
            if leader_data["verdict"] != validator_data["verdict"]:
                return False
            return abs(int(leader_data["confidence"]) - int(validator_data["confidence"])) <= 25

        result = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.verdicts[claim_id] = result["verdict"]
        self.confidences[claim_id] = u256(int(result["confidence"]))
        self.explanations[claim_id] = result["explanation"]
        self.checked[claim_id] = True
        submitter = self.submitters[claim_id]
        if result["verdict"] == "TRUE":
            self.submitter_true[submitter] = self.submitter_true.get(submitter, u256(0)) + u256(1)
        elif result["verdict"] == "FALSE":
            self.submitter_false[submitter] = self.submitter_false.get(submitter, u256(0)) + u256(1)

    @gl.public.view
    def get_claim(self, claim_id: u256) -> str:
        if claim_id >= self.claim_count:
            return json.dumps({"error": "unknown claim id"})
        return json.dumps(
            {
                "id": str(claim_id),
                "claim": self.claims.get(claim_id, ""),
                "source_url": self.sources.get(claim_id, ""),
                "submitter": str(self.submitters.get(claim_id, Address("0x0000000000000000000000000000000000000000"))),
                "checked": bool(self.checked.get(claim_id, False)),
                "verdict": self.verdicts.get(claim_id, ""),
                "confidence": str(self.confidences.get(claim_id, u256(0))),
                "explanation": self.explanations.get(claim_id, ""),
            }
        )

    @gl.public.view
    def get_submitter_record(self, who: str) -> str:
        addr = Address(who)
        return json.dumps(
            {
                "address": str(addr),
                "total_claims": str(self.submitter_total[addr]) if addr in self.submitter_total else "0",
                "true_claims": str(self.submitter_true[addr]) if addr in self.submitter_true else "0",
                "false_claims": str(self.submitter_false[addr]) if addr in self.submitter_false else "0",
            }
        )

    @gl.public.view
    def get_claim_count(self) -> u256:
        return self.claim_count
