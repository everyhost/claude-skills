# Fix plan

A fix plan is written only when the person asks for one, after they have the report. This skill writes the plan. It does not carry it out.

## Why it is separate

A report can be trusted because nothing was touched to produce it. Fixes change a business's shop, cost money and can go wrong. The person decides which ones to do, who does them and when.

## Before writing one

Ask, if you do not already know:

1. Is there a tested backup and a way to restore it?
2. Is there a staging copy of the shop where changes can be tried first?
3. Who will carry out the work, and can they reach the server?

If the answer to the first two is "no" or "not sure", the first two items of the plan are to put those in place. Do not write steps that change a live shop with no way back.

## Format

```markdown
# Fix plan: <project folder name>

Based on the store check of <date>. Nothing in this plan has been done.

## Order of work
| Step | Finding | What changes | Where to try it first | Who | Effort |

## Step <n>: <headline>
- **Fixes finding:** <ID>
- **Why now:** <what it blocks or what risk it removes>
- **Needs first:** <earlier steps, access, a decision>
- **Before you start:** <what to back up, and how to check the backup>
- **Do:** <numbered actions with exact commands where there are any>
- **Check it worked:** <what to look at, and what you should see>
- **If it goes wrong:** <how to go back>
- **Affects:** <downtime, customers, other systems>
```

## Rules

- **Order by dependency, then by severity.** Things that expose secrets come first. Things that block other steps come before the steps they block.
- **Every command is one the shop's developer runs**, not you. Say what each command does in plain words before giving it.
- **Changing exposed secrets is its own step**, with the full list of kinds of secret from the finding. Removing a file from version control does not remove it from history.
- **Version upgrades are a project, not a step.** The plan says what to prepare and decide. It does not script the upgrade.
- **No steps for things marked Unavailable** until the missing evidence has been gathered. The step is "find out", with the read-only way to do it.
- **Staging first.** Anything that touches code, packages or settings is tried on a copy before the live shop.
- Keep the same neutrality as the report: no suppliers recommended.

## If the person asks you to make the changes

Say that this skill only reads and reports, and that the plan is written so their developer, or another tool they choose and supervise, can carry it out. If they still want help with a specific change in their own working copy, that is ordinary development work outside this skill: treat it as a new request, confirm exactly which files may be changed, and keep it away from any live server.
