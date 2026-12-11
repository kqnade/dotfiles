---
name: responsibility-boundary
description: Implement features or fix defects by splitting responsibilities first, verifying observable behavior at call boundaries, and adding a test only when existing checks miss a costly regression. Use for implementation and bug fixes, not review-only or documentation-only work.
---

# Responsibility Boundary

Follow the current request, repository instructions, and client/account restrictions.
Preserve unrelated changes. Do not publish, push, open PRs, or mutate shared environments
without explicit authorization.

## Split first

1. Identify the responsibilities the change touches.
2. Separate call design from implementation design: how callers use the surface, and what
   differs before and after execution.
3. Keep units cohesive around one reason to change. Separate policy from mechanism, I/O from
   judgment, orchestration from detail.
4. Isolate time, randomness, network, and clocks at real boundaries. Do not scatter ad-hoc
   fetches or widen private APIs only for tests.

## Decide whether a contract test is required

Verify with existing checks and by running the changed behavior. A defect fix, new file, or
removal does not by itself require a test. Add one only when a boundary contract appears or
changes, a regression there would be costly and silent, and existing checks would not catch it.

When a test is required:

- Name the expected behavior.
- Extend the suite that owns the boundary before creating a new one.
- Assert only results observable from outside the unit.
- Prefer real in-repo collaborators; limit doubles to external or contract boundaries.
- Do not copy implementation constants, lists, structures, or output into expectations, and do
  not use doubles only to replay a call sequence.

Do not commit tests written to explore or reproduce a problem, tests that only prove something
removed is absent, or one test per defect, platform, or edge case where one observable outcome
suffices. Remove tests the change makes redundant. Do not use Red→Green cycles or record
Red/Green evidence.

## Implement the minimum

Make the smallest change that satisfies the call contract and request. Avoid speculative
abstractions and unrelated cleanup. Handle failures explicitly.

## Finish

Run verification appropriate to the changed boundary and repository contract. Keep artifacts
free of conversation- or edit-process residue. Report what changed, commands and results, and
anything unverified. Persist a handoff only when requested. Do not draft PR titles or bodies;
return bullet material only when asked.
