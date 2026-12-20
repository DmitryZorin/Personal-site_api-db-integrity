# Filler Blocklist — QA Report Humanizer

Copy-paste blocklist of banned filler phrases. Use as an editing aid when rewriting QA reports, bug reports, test summaries, and status updates. Preserve exact quoted errors, endpoint names, test names, and evidence even if they contain a listed phrase.

## Banned filler phrases

- "Test execution was completed successfully" — opens with a claim that often contradicts the body; lead with the failures instead
- "A critical defect was identified in the [X] module" — category bucket, no specifics; name the actual broken behavior
- "demonstrating significant improvement" — vague causality; state the actual cause if known
- "showcasing the team's commitment to quality" — conveys zero information; pure AI tell
- "Several high-risk areas have been identified" — doesn't name the areas; name them with evidence
- "The team recommends continued vigilance and proactive testing" — generic risk language; name the specific checks
- "completed without issues" / "returned positive results" / "executed as expected" — synonym cycling; collapse to one statement
- "Moving forward, the focus will be on continuous improvement" — optimistic closer with no information; delete it
- "Quality metrics continue to trend positively" — no test results or blockers; add evidence first
- "the team is aligned on priorities" — conveys zero information; pure AI tell
- "This postmortem aims to provide…" — meta-writing; start with what broke

## Synonym-cycling tells

Collapse these chains into one statement:
- "passed successfully / completed without issues / returned positive results / executed as expected"
- "identified / discovered / found / uncovered" (when used to avoid naming what was found)

## Passive-voice "who broke it" dodges

- "An issue was identified" → "The [endpoint] returns [error] when [condition]"
- "A defect was found in the [module]" → "The [endpoint] [specific broken behavior]"

## Grep-ready regex (optional language screening)

```
\b(Test execution was completed successfully|demonstrating significant improvement|showcasing the team's commitment|Several high-risk areas have been identified|continued vigilance|the team is aligned|Moving forward, the focus will be|Quality metrics continue to trend positively)\b
```

Use this to screen drafts for AI-generated filler before delivering a QA report. A match inside an exact error string or required quotation is preserved.

## Editing aid

When you find a banned phrase:
1. Identify the specific fact it was hiding.
2. Replace the phrase with that fact (or state the fact is unknown).
3. Lead with what broke / what's risky / what to do.
4. Read it out loud — if you wouldn't say it in standup, rewrite it.
