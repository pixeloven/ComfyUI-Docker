# Contributing

## Merging

The maintainer decides every merge along two dimensions: **alignment** and **risk and complexity**.

### Alignment: is this what was asked for?

- When a request leaves real room for interpretation, ask the maintainer before you build. The cases are two reasonable designs, an unstated trade-off, or a scope boundary you would have to guess. Ambiguous requirements are a decision to settle, not something to resolve in a pull request.
- At review time, check the change against the request and the decisions recorded for it. If the change makes a choice the requirements did not settle, raise it as a question for the maintainer rather than merging it. The answer decides whether the change merges as is, changes, or is redone.

### Risk and complexity: the seven gates

A change is **low** risk only when every gate holds:

| # | Gate | Holds when |
|---|---|---|
| 1 | Checks | Every required check is green, with no waiver, and the review pipeline passed with no open findings |
| 2 | Scope | It implements an approved task and stays inside it |
| 3 | Live effect | Merging changes nothing live: no deploy, apply, release, publish or auto-sync to a running system |
| 4 | Sensitivity | It touches none of: auth, permissions, secrets or credentials, security controls, network exposure, storage, backups, data deletion, migrations or schema, CI permissions or branch protection, agent instructions and safety rules |
| 5 | Reversibility | A plain revert fully undoes it |
| 6 | Size and novelty | About 400 changed lines or fewer, excluding generated files and lockfiles, and no new runtime dependency |
| 7 | Exposure | No private or internal detail lands in a public repository |

### What happens

| | Low (all gates hold) | Medium (gate 2, 3, 5 or 6 fails) | High (gate 4 or 7 fails, or destructive or irreversible) |
|---|---|---|---|
| **Clearly aligned** | **Auto:** an authorized agent may merge it, records it in the merge log, and tells the maintainer afterwards | **Approve:** a one-line summary and a link; wait for the maintainer's merge word | **Review:** the maintainer reads the change before any merge word |
| **Alignment unclear** | **Decision:** ask the maintainer the requirement question; the pull request waits | Decision | Decision |

Never waive a failing or missing check unless the maintainer names that check. When torn between two levels, use the stricter one.
