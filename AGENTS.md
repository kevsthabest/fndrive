# Working in this repo

- **SPEC.md is locked.** Implement what it says. If the design is wrong,
  stop and propose an amendment in Handoff.md — never silently diverge.
- **PLAN.md is the work order.** Respect the prerequisites and phase gates;
  a phase is done when its SPEC §10 verification evidence is recorded in
  Handoff.md.
- **Claim before you touch.** Add a row to the Handoff.md claim log (date,
  seat, step, branch) before starting a step; one branch per task,
  `agent/<role>/<ticket>`.
- **Names:** never the owner's personal name in commits, issues, or PR
  text — write "Decision" or "the owner".
- Comments explain WHY, in plain sentences — never restate the code.
- DOS-side code targets the pinned FreeDOS kernel in
  `kevsthabest/dynabook-freedos`, not generic MS-DOS assumptions.
