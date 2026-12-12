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


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


class AdjudicatedEscrow(gl.Contract):
    """Two-party prediction escrow resolved by AI-validator adjudication.

    Two parties stake equal amounts of GEN on opposite sides of a yes/no
    question. Anyone can trigger resolution: validators fetch the evidence
    URL, judge the outcome against the written resolution criteria with an
    LLM, and must independently agree on the outcome field before the pot
    is paid out. UNDETERMINED refunds both sides.
    """

    question: str
    criteria: str
    evidence_url: str
    creator: Address
    party_yes: Address
    party_no: Address
    stake: u256
    status: str  # OPEN -> FUNDED -> RESOLVED
    outcome: str  # YES / NO / UNDETERMINED
    reasoning: str

    def __init__(self, question: str, criteria: str, evidence_url: str):
        self.question = question
        self.criteria = criteria
        self.evidence_url = evidence_url
        self.creator = gl.message.sender_address
        self.party_yes = Address("0x0000000000000000000000000000000000000000")
        self.party_no = Address("0x0000000000000000000000000000000000000000")
        self.stake = u256(0)
        self.status = "OPEN"
        self.outcome = ""
        self.reasoning = ""

    @gl.public.write.payable
    def join_yes(self) -> None:
        self._join(True)

    @gl.public.write.payable
    def join_no(self) -> None:
        self._join(False)

    def _join(self, yes_side: bool) -> None:
        if self.status != "OPEN":
            raise gl.vm.UserError("[EXPECTED] escrow is not open")
        value = gl.message.value
        if value == u256(0):
            raise gl.vm.UserError("[EXPECTED] stake must be positive")
        sender = gl.message.sender_address
        if yes_side:
            if self.party_yes != Address("0x0000000000000000000000000000000000000000"):
                raise gl.vm.UserError("[EXPECTED] YES side already taken")
            if sender == self.party_no:
                raise gl.vm.UserError("[EXPECTED] same party cannot take both sides")
            self.party_yes = sender
        else:
            if self.party_no != Address("0x0000000000000000000000000000000000000000"):
                raise gl.vm.UserError("[EXPECTED] NO side already taken")
            if sender == self.party_yes:
                raise gl.vm.UserError("[EXPECTED] same party cannot take both sides")
            self.party_no = sender
        if self.stake == u256(0):
            self.stake = value
        elif value != self.stake:
            raise gl.vm.UserError("[EXPECTED] stake must match the first party exactly")
        if (
            self.party_yes != Address("0x0000000000000000000000000000000000000000")
            and self.party_no != Address("0x0000000000000000000000000000000000000000")
        ):
            self.status = "FUNDED"

    @gl.public.write
    def resolve(self) -> None:
        if self.status != "FUNDED":
            raise gl.vm.UserError("[EXPECTED] escrow is not fully funded")
        question = self.question
        criteria = self.criteria
        evidence_url = self.evidence_url

        def leader_fn() -> typing.Any:
            evidence = _fetch_text(evidence_url) if evidence_url else ""
            prompt = f"""You are adjudicating a prediction escrow. Decide the outcome strictly from the evidence and the resolution criteria. Do not use outside knowledge beyond what the evidence shows; if the evidence is missing or inconclusive, answer UNDETERMINED.

Question: {question}

Resolution criteria: {criteria}

Evidence (fetched from {evidence_url}):
{evidence}

Respond with ONLY this JSON, no other text:
{{"outcome": "YES" or "NO" or "UNDETERMINED", "reasoning": "one or two sentences citing the evidence"}}
"""
            raw = gl.nondet.exec_prompt(prompt)
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            data = json.loads(cleaned)
            outcome = str(data.get("outcome", "UNDETERMINED")).upper()
            if outcome not in ("YES", "NO", "UNDETERMINED"):
                outcome = "UNDETERMINED"
            return {"outcome": outcome, "reasoning": str(data.get("reasoning", ""))[:500]}

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            leader_data = leader_result.calldata
            validator_data = leader_fn()
            # Partial-field matching: outcomes must match exactly; reasoning may differ.
            return leader_data["outcome"] == validator_data["outcome"]

        result = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.outcome = result["outcome"]
        self.reasoning = result["reasoning"]
        self.status = "RESOLVED"
        pot = self.stake * u256(2)
        if self.outcome == "YES":
            _Recipient(self.party_yes).emit_transfer(value=pot)
        elif self.outcome == "NO":
            _Recipient(self.party_no).emit_transfer(value=pot)
        else:
            _Recipient(self.party_yes).emit_transfer(value=self.stake)
            _Recipient(self.party_no).emit_transfer(value=self.stake)

    @gl.public.view
    def get_state(self) -> str:
        return json.dumps(
            {
                "question": self.question,
                "criteria": self.criteria,
                "evidence_url": self.evidence_url,
                "creator": str(self.creator),
                "party_yes": str(self.party_yes),
                "party_no": str(self.party_no),
                "stake": str(self.stake),
                "status": self.status,
                "outcome": self.outcome,
                "reasoning": self.reasoning,
            }
        )
