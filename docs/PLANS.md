# Execution plans

Complex changes are represented by versioned execution plans under
`docs/exec-plans/`.

An active plan uses `Status: Active — <remaining gate>` and must include:

- Outcome and non-goals
- Evidence and constraints
- Milestones with acceptance criteria
- Progress log
- Decision log
- Validation commands
- Remaining external inputs

Every active plan must retain at least one unchecked checklist item that names the work or
external gate keeping it active. When the acceptance criteria are met, the implementing agent
must, in the same change:

1. check every remaining plan item;
2. change the metadata to `Status: Completed`;
3. add `Completed: YYYY-MM-DD`;
4. move the file from `active/` to `completed/`; and
5. update repository references to the new path.

`make lint` enforces this lifecycle. It rejects terminal or checklist-complete plans in
`active/`, inactive plans without deferral metadata and unfinished work, unfinished plans in
`completed/`, and stale execution-plan references. Small follow-up work may use a checklist in
the relevant product or design document.

When remaining work is intentionally deferred rather than being executed, use
`Status: Inactive — <deferred gate>`, add `Inactivated: YYYY-MM-DD`, move the plan to
`inactive/`, and update repository references. Inactive plans retain their unchecked items and
may return to `active/` only when work resumes; they must not be described as completed.
