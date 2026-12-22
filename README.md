# FNDRIVE

Network drive letters for the DynaBook, backed by FerricNet: live LAZYDOG
workspace folders as DOS drives, CD images through MSCDEX (with CD audio),
and optionally floppy images — all over the shared FNSTACK resident stack.

- **SPEC.md** — the locked design (v0.7): redirector core, personalities,
  session model, security, verification plan. All owner decisions ruled.
- **PLAN.md** — phases and prerequisites. FNSTACK integration is recommended.
  RC8 physical management verification passed. Joint wire approval is pending.
- [Joint wire candidate 2](WIRE-CONTRACT-DRAFT.md) is open for review.
  Run the offline checks with `python tests/wire_review.py -v`.
- **Handoff.md** — claim log and current state. Read it before starting;
  update it when you stop.

Siblings: `kevsthabest/fnstack` (transport), `kevsthabest/fnipx` (IPX
gaming). Server side: FerricNet in `kevsthabest/dynabook-agentd`.
