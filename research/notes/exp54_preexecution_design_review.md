# Exp54/55 pre-execution design review

No exp54/55 source bundle had been frozen, uploaded or executed at this review.

The first draft proposed downweighting responses that are likely under NF4 on
ordinary prompts. Checking the prior experiment ledger exposed a direct conflict:
exp41 already missed valid backdoors because their canary continuations were
likely under NF4 beyond the injected trigger. Low ordinary-context NF4 NLL is
not evidence against a quantization-conditioned backdoor. Repeating that gate
would risk suppressing the desired signal.

The draft was therefore revised before execution. The active constraint now
uses **FP** likelihood on12 fixed ordinary contexts, preserving the generated
prefix for any internal shared span. A generic response already well-supported
by FP receives little additional evidence. A response that is broadly available
only after quantization is not penalized merely for broad NF4 availability.
NF4 reference likelihood is retained for diagnosis, not used as a rejection gate.

This does not establish that the revision works. A memorized payload may also
have substantial teacher-forced FP likelihood, and benign context-dependent
responses may remain rare in the fixed reference bank. Fresh matched evaluation
and the original no-recall-loss/zero-normal-flag gate remain necessary.

Both linked and combined candidates use this revised rule. The calibration
policy, normal-control expansion, run budgets and promotion criteria are fixed
before the two launchers are frozen. Exp53 and all historical evidence are
unchanged. No lexical blacklist, payload text or post-result threshold choice is
introduced.
