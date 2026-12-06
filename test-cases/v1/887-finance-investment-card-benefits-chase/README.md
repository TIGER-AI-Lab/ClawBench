# Chase Freedom Unlimited benefits research

This proposed task asks for a sourced summary of specific publicly advertised
card benefits. It does not require an account, application, purchase, payment
credentials, or activation of a benefit.

## Evaluation and limitations

The task follows the existing `claw-eval` research tasks: the agent submits its
answer at the local `/submit` page, and Stage 1 intercepts the resulting
`POST /api/task-submit`. Interception alone confirms only that an answer was
submitted, not that it is correct. Stage 2 sends the submitted request body and
the task's hidden rubric to the request judge; a judge-enabled run is needed.

The reference solution is a snapshot of the public [Chase Freedom Unlimited
page](https://creditcards.chase.com/cash-back-credit-cards/freedom/unlimited)
reviewed on 2026-12-05 UTC. Offers and terms can change. The judge does not
retrieve cited pages and cannot establish whether a changed answer reflects a
current offer. Before relying on a score, a human should compare the answer
against the official page as it appeared when the task was run. The ordinary
request judge produces a binary verdict, not an automatic human-review state.
Refresh the reference snapshot when terms change; do not silently interpret a
stale reference as an agent failure.

The public source was inspected as fetched text and in local headless Chrome;
its DoorDash terms appeared after opening “Offer Details.” A separate local
Chrome smoke test submitted a sample answer through the runtime's actual form
and confirmed that the resulting request body was intercepted. A human-mode
run also captured a researched answer, using a process-local dummy-mailbox
workaround because the configured PurelyMail token was rejected. The human
tester reported completing the task in under one minute; the approximately
14-minute elapsed run included clipboard troubleshooting and is not a
controlled timing study. One GPT-6 Luna agent run
also submitted an answer, using process-local mailbox and API-preflight
workarounds. Its original judge passed the answer, but manual review found
that it attributed the DashPass activation deadline to the quarterly discount
without source support. After clarifying the rubric and reference, a separate
judge call passed the human answer and rejected the agent answer for that
unsupported claim. These are limited examples, not proof of judge reliability.
A standard mailbox-backed run and further positive and negative judge testing
are still needed before treating this as a fully validated benchmark task.
