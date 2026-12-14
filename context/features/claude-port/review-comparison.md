# Review shapes compared: the built-ins and five other tools

Researched 2026-12-14 by a subagent. Primary sources only (docs, plugin and prompt files, engineering blogs); "n/d" means not documented in what was read. This is evidence for [Q9](decisions/Q9.md). The run evidence is in [review-evaluation.md](review-evaluation.md).

The current `code-review` skill is a close copy of [Matt Pocock's](https://github.com/mattpocock/skills/blob/main/skills/engineering/code-review/SKILL.md): the same two axes, the same "under 400 words" limit, a fixed starting commit, and Fowler code smells as a checklist.

## Comparison

| Tool | What it checks | Checks the ticket? | Severity levels | False-positive control | Agents | Repo rules read |
|---|---|---|---|---|---|---|
| **Ours, current** | Standards and Spec | Yes: INDEX, PRD, frozen contract | major/minor/nit | Coordinator verifies by hand; fresh reviewers repeat rejected findings | 2, fresh each round | AGENTS.md, .cursor/rules |
| **Ours, proposed** | Correctness, Spec, Conventions | Yes: one row per AC | blocking/follow-up/nit | Coordinator verifies; rejected findings passed to later rounds | 2–3 | CLAUDE.md, .claude/rules, .agents/standards |
| [Claude Code Review / `/code-review`](https://code.claude.com/docs/en/code-review) | Correctness; [CLAUDE.md breaks](https://code.claude.com/docs/en/code-review-customize) | No | Important / Nit / [Pre-existing](https://code.claude.com/docs/en/code-review-pull-requests) | A verify step, then dedupe; a later review reads replies to its earlier findings | "Several" (local count n/d) | CLAUDE.md on the path, REVIEW.md |
| [`/code-review ultra`](https://code.claude.com/docs/en/ultrareview) | Bugs | A note in plain words | n/d | Every finding reproduced independently | Many | n/d |
| [Anthropic `code-review` plugin](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/code-review/commands/code-review.md) | 2 CLAUDE.md agents, 2 bug agents (diff only / surrounding code) | PR title and body | n/d | A validator per finding, plus a "do NOT flag" list | 4 + validators | CLAUDE.md, with the rule quoted |
| [`/security-review`](https://github.com/anthropics/claude-code-security-review/blob/main/.claude/commands/security-review.md) | Security | No | HIGH/MEDIUM | Per-finding score 1–10; below 8 dropped | 1 + N filters | Filter file |
| [CodeRabbit](https://docs.coderabbit.ai/guides/linked-issues) | Six categories | Yes: Addressed / Not addressed / Unclear | Critical…Info | Linter hints; [Learnings](https://docs.coderabbit.ai/guides/learnings) | n/d | CLAUDE.md, .claude/rules, AGENTS.md and more |
| [Greptile](https://www.greptile.com/docs/how-greptile-works/memory-and-learning.md) | Bugs + custom rules | n/d | P0/P1/P2 | Learns from reactions and which comments got fixed; logic errors are never muted | Agentic | CLAUDE.md, .claude/rules, AGENTS.md |
| [Copilot](https://docs.github.com/en/copilot/concepts/agents/code-review) | General | Indirectly | n/d | n/d | Agentic | copilot-instructions, AGENTS.md |
| [Cursor Bugbot](https://cursor.com/blog/building-bugbot) | Logic, performance, security | n/d | high/medium | Was 8 shuffled passes + vote + validator; now 1 agent. Tracks resolution rate | 1 | BUGBOT.md, earlier PR comments |
| [Qodo PR-Agent](https://github.com/qodo-ai/pr-agent/blob/main/pr_agent/settings/pr_reviewer_prompts.toml) | Bugs, security, rules | Yes: compliant / not / **needs human verification** | Risk + 0–10 confidence | A realistic trigger per issue; rules cited by file | 1 prompt (inferred) | Repo context, ADRs |
| [obra/superpowers](https://github.com/obra/superpowers/blob/main/skills/requesting-code-review/code-reviewer.md) | Plan alignment, quality, tests | Yes: Missing / Extra / Misunderstood | Critical/Important/Minor | A "declined to judge" list; [scoped re-review](https://github.com/obra/superpowers/blob/main/skills/subagent-driven-development/re-review-prompt.md) | 1 per task + final | The plan |

## Where ours is already ahead

- Its spec check is the deepest: a frozen contract and per-AC evidence. Only CodeRabbit, PR-Agent, and superpowers look at a ticket at all.
- It is a fix → re-review loop with a gate. Most tools comment once and stop.
- The axes stay separate, so a pass on one axis cannot hide a failure on another.
- Passing rejected findings forward is already standard: Claude Code Review and Bugbot both read replies to earlier comments.

## Ideas worth taking, ranked

1. **Scoped re-review from round 2.** Mark each earlier finding ADDRESSED or NOT ADDRESSED and review only the fix diff. Keep the full diff for the final review (superpowers).
2. **Back every behaviour claim with `file:line` evidence**, and say how it was verified (Claude Code Review). This targets the TCD-3996 repeat.
3. **Structured failure-mode fields:** trigger, `detected_by`, `covered_in_this_pr` (PR-Agent). These feed "remediation sweeps the flow".
4. **A fourth Spec state, "needs human / user-path verification"**, routed to Playwright acceptance (PR-Agent, CodeRabbit "Unclear").
5. **A "declined to judge" list**, which the coordinator rules on (superpowers). This targets the MC-12 miss.
6. **An explicit "do NOT flag" list:** pre-existing issues, linter territory, silenced rules, intentional changes (Anthropic plugin).
7. **Pre-existing as its own severity that never gates** (Claude Code Review).
8. **Two different bug reviewers:** one reads only the diff, one reads the surrounding code (Anthropic plugin). A/B test it first: Bugbot dropped multi-pass voting.
9. **Track the resolution rate per axis** from `events.log` (Bugbot).
10. **Turn rejections that repeat across runs into rule lines.** Never mute logic findings (Greptile, CodeRabbit).

**Naming:** a skill named `code-review` shadows the built-in `/code-review` ([docs](https://code.claude.com/docs/en/code-review-local)). Pocock reports this as his skill's most-reported problem. `/10x:review` avoids it.

## Not verified from a primary source

How many agents local `/code-review` runs; Copilot's severity levels and whether it learns from feedback; CodeRabbit's agent count; whether Bugbot or Greptile check tickets; that PR-Agent is a single call. `cursor.com/docs/bugbot` now redirects to a `docs.grok.com` page; why is unclear.
