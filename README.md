# GenLayer Intelligent Contracts

Two Intelligent Contracts built and tested on GenLayer Studionet (chain 61999)
for Season 2 builder contributions. Both use validator-agreed LLM judging over
fetched evidence, with no trusted oracle or admin.

## AdjudicatedEscrow

`adjudicated_escrow.py`

Two parties stake equal GEN on opposite sides of a yes/no question. Anyone
triggers `resolve()`; validators fetch the evidence URL (rendered page text),
judge the outcome against the written resolution criteria with an LLM, and must
independently agree on the outcome field (partial-field matching via
`run_nondet_unsafe`) before the pot pays out on finalization. UNDETERMINED
refunds both sides. Equal stakes are enforced, one party per side, and
same-party double joins are rejected.

Tested end-to-end on Studionet with real transactions:

- Contract: `0x9BE5d60AF8B155aFCFA8128d542E2DD0081475a3`
  https://explorer-studio.genlayer.com/address/0x9BE5d60AF8B155aFCFA8128d542E2DD0081475a3
- Deploy tx: `0x74e23b2a878fe3db2d93d9442465fdd71f6d2ca665b351a4121ed2a29557c359`
- join_yes tx (1 GEN): `0x9709fabf7ba715248c4a09e75989a78723b3a785d58150df1b56a4b74c406b72`
- join_no tx (1 GEN, test counterparty): `0x9b4b7ce851d8fcb2801bc994770ac3a6e28ee4d531c2991d605412a121e1b1d9`
- resolve tx: `0x160649253c8d6f1a3e6ba6e0e2f344974680d92d2eb789f5d1125f730c9bcd36`
- Outcome: YES, with evidence-grounded reasoning quoting the source page.
  Payout verified on-chain after finalization (winner balance 98.999 -> 100.999 GEN).

Studio import: https://studio.genlayer.com/?import-contract=0x9BE5d60AF8B155aFCFA8128d542E2DD0081475a3

## ClaimChecker

`claim_checker.py`

Anyone submits a claim plus a source URL. Validators fetch the source
(rendered text with raw-GET fallback), independently judge the claim, and must
agree on the verdict exactly and on confidence within a 25-point tolerance
before the verdict (TRUE / FALSE / MISLEADING / UNVERIFIABLE) is stored with an
explanation. Submitters accumulate a public track record (total / true / false
claims). Judging is source-grounded only: if the source does not address the
claim, the verdict is UNVERIFIABLE.

Tested on Studionet:

- Contract (final): `0x1043fc9f7FF7fC9b0446e379EbAcA7754d2Db31E`
  https://explorer-studio.genlayer.com/address/0x1043fc9f7FF7fC9b0446e379EbAcA7754d2Db31E
- Deploy tx: `0x9229a5d810850e81be4019bc2aabb8d39129bdbd4a2635db3537d934c1b5cc9f`
- Earlier iteration with TRUE verdict (confidence 100):
  contract `0xC171562B9A003c3a4387DB8322E87047cFb3751a`,
  check tx `0x2eefaa37a03e213d063c66202551d883fd1e8540987ae3995a03feb1c9770185`

Studio import: https://studio.genlayer.com/?import-contract=0x1043fc9f7FF7fC9b0446e379EbAcA7754d2Db31E

## Notes

- Testnet only. No mainnet funds involved.
- Clarke (chain 4221) deployments follow from the same source.
