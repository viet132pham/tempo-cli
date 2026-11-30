# tempo-cli

A small command-line client for **Tempo Timesheets (Jira Cloud)**: see the hours you are booked for, the hours you have logged, and log time from the terminal. It works on its own, or as one piece of a Claude Code toolkit.

- Calls the Tempo REST API v4 (`https://api.tempo.io/4`) with your personal **Tempo API token**.
- **Tempo only.** Tempo knows issues by their **numeric id** (`74929`), not by key (`PROJ-8`) or title. Converting between id and key is Jira's job (for example the Jira connector in Claude), not this tool's.
- One Python 3.8+ file using only the standard library: nothing to `pip install`.
- Runs only when called: no daemon, nothing in the background.
- Stable `--json` output and exit codes for scripts and AI agents.

> The CLI's own messages (help text, errors, summaries) are in Vietnamese. Commands, flags and JSON keys are in English.

![Python](https://img.shields.io/badge/Python-3.8+-3776ab?logo=python&logoColor=white)
![Tempo](https://img.shields.io/badge/Tempo-API_v4-0052cc?logo=jira&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

---

## Install

```bash
git clone https://github.com/viet132pham/tempo-cli.git ~/tempo-cli
chmod 755 ~/tempo-cli/tempo
mkdir -p ~/.local/bin
ln -s ~/tempo-cli/tempo ~/.local/bin/tempo   # ~/.local/bin must be on your PATH
tempo --version
```

> The shebang is `#!/usr/bin/python3 -I`. If your `python3` lives elsewhere, run `python3 -I ~/tempo-cli/tempo ...`.

## Create a token

Jira → **Tempo → Settings → API Integration → New Token** → **Custom Access**, and tick only:

| Scope | Used by |
|---|---|
| View plans | `tempo plans`, `tempo day` |
| View worklogs | `tempo worklogs`, `tempo day`, the check before logging |
| View accounts | `tempo accounts` |
| Manage worklogs | `tempo log` (only if you want to log time from the CLI) |

Pick a short expiry (for example 90 days). A missing scope shows up as an `HTTP 403` scope error.

## Log in

Run this **in your own terminal**, not through an AI agent:

```bash
tempo login
```

| Prompt | Enter |
|---|---|
| Tempo API token | Paste the token (typed hidden). Press Enter to keep an existing one |
| Jira accountId | Jira → avatar → **Profile**, the last part of the URL `…/people/<accountId>` (pasting the whole URL works too). Tempo has no "who am I" endpoint, so this is asked once |

The token is tested against the API first and saved only if it works, in `~/.config/tempo/` (folder mode `700`): `token` (mode `600`) and `config.json` (API URL + accountId).

For another data centre (EU/US) use `tempo login --url https://api.eu.tempo.io/4`.

## Commands

Date ranges (for `plans`, `worklogs`): `--date D` | `--week` | `--from D --to D`, where `D` is `today`, `yesterday` or `YYYY-MM-DD`. Default: today; at most 62 days.

Every command supports `--json` (see [Use from scripts and AI agents](#use-from-scripts-and-ai-agents)); `day`, `plans` and `worklogs` also accept `--raw` to print the original Tempo API data for debugging.

### Read

| Command | What it does |
|---|---|
| `tempo me` | Checks the token and accountId, and shows hours logged today |
| `tempo day [D]` | One day: required hours, booked hours, logged hours, what is left |
| `tempo plans [range]` | Booked hours per day (recurring weekly plans included) |
| `tempo worklogs [range]` | Worklogs per day: start time, duration, issue id, log type, description |
| `tempo attrs` | Worklog attributes configured in your Tempo (for example *Log type*, *OT Type*) and their allowed values |
| `tempo accounts [--q text]` | Tempo accounts |

```text
$ tempo day
# 2026-11-16 (Mon) — required 7h45m · booked 2h45m · logged 5m · left 7h40m

Booked:
  2h45m   09:00  issue 78879

Logged:
  08:00  5m      issue 74929    [Development] #150656  Test tempo-cli
```

*(Output translated for this README; the real labels are in Vietnamese.)*

### Write: log time

```bash
tempo log <issue_id> <duration> --desc "<description>" [--type "<log type>"] [--ot <ot type>] [--date D] [--start HH:MM] [--dry-run]
```

It mirrors Tempo's **Log Time** form:

| Form field | Argument |
|---|---|
| Work item | numeric `issue_id` (required) |
| Date | `--date` (default today) |
| Time spent | `2h`, `30m`, `1h30m`, `1.5h` (required) |
| Start time | `--start HH:MM`; if omitted, right after the day's last worklog, or `08:00` if there is none |
| Description | `--desc` (required) |
| Log type | `--type`; the default is the value set in `DEFAULT_LOG_TYPE` at the top of the script. Matching ignores case and Vietnamese accents. Run `tempo attrs` to see your company's values |
| OT Type | `--ot` (only for overtime; values come from `tempo attrs`) |

- Log time against the **real task**, not the booking issue of a plan.
- A summary is always printed before sending (issue, time, log type, hours logged that day before → after). `--dry-run` prints it without sending.
- If a field your Tempo marks as required is missing, the tool stops with an error and sends nothing.
- There is no edit or delete command: change worklogs in the Tempo UI.

**Finding the issue id for a key** (by hand): open `https://<jira-site>/rest/api/3/issue/<KEY>?fields=id` in a browser where you are logged in to Jira and read `"id"`. Or check `tempo worklogs`: an older worklog described as `Working on work item <KEY>` shows the id of that key.

```bash
tempo log 74929 1h30m --desc "Working on work item PROJ-8" --dry-run
tempo log 74929 1h30m --desc "Working on work item PROJ-8"
tempo log 80123 30m --desc "Review PR" --type "Code review" --start 14:00
```

## Use from scripts and AI agents

Scripts, skills and agents that combine this tool with others (Jira, Mattermost…) should read `--json`, not the text output. For example: `tempo day --json` → take each `issueId` → look up key and title in Jira → display; or key → id via Jira → `tempo log <id> ... --json`.

**Exit codes**

| Code | Meaning | Examples |
|---|---|---|
| `0` | OK | |
| `1` | Runtime error | API error, network down, token missing a scope (403) |
| `2` | Bad input | Invalid date, duration or log type; a key passed instead of an id |
| `3` | Login needed | `tempo login` never run, or token expired → the user runs `tempo login` |

Errors always go to stderr; stdout carries only results.

**`--json` output** (durations in seconds; unknown fields are `null`):

| Command | Returns |
|---|---|
| `me` | `version`, `tempo.{ok, url}`, `accountId`, `loggedTodaySeconds` |
| `day` | `date`, `weekday`, `requiredSeconds`, `bookedSeconds`, `loggedSeconds`, `remainingSeconds`, `bookings[]`, `worklogs[]` |
| `plans` | `from`, `to`, `bookedSeconds`, `plans[]` |
| `worklogs` | `from`, `to`, `totalSeconds`, `worklogs[]` |
| `attrs` | `[{key, name, type, required, values[]}]` |
| `accounts` | `[{key, name, status}]` |
| `log` | `dryRun`, `createdId` (`null` on a dry run), `worklog{issueId, date, startTime, startTimeSource, seconds, description, attributes}`, `loggedBeforeSeconds`, `loggedAfterSeconds` |

- Worklog: `id`, `issueId`, `date`, `startTime` (HH:MM), `seconds`, `description`, `attributes` (for example `{"Log type": "<value>"}`).
- Booking / plan: `planId`, `itemType` (`ISSUE`/`PROJECT`), `itemId`, `issueId` (for issues), `date`, `startTime`, `seconds`, `description`.

## Use with Claude Code

Claude calls `tempo` through its Bash tool and reads the output. Merge the rules from [`claude-settings.example.json`](claude-settings.example.json) into the existing arrays of `~/.claude/settings.json` (do not overwrite the whole file):

| Group | Commands | Effect |
|---|---|---|
| `allow` | `me`, `day`, `plans`, `worklogs`, `attrs`, `accounts` | Read-only; Claude runs them without asking |
| `ask` | `log` (including `--dry-run`), `logout` | You approve every call |
| `deny` | `login`, reading `~/.config/tempo/` | Claude cannot log in on its own or read the token |

## Security

- The token acts on your behalf within the scopes you chose. Do not use it on a machine where other people can access your account.
- Never commit the token: it lives in `~/.config/tempo/`, outside the repo, and `.gitignore` blocks it too.
- Worklogs feed timesheets and KPIs: always read the summary before logging. The tool has no command to submit a period.
- The tool only calls URLs under the configured Tempo API base (pagination links included).
- `tempo logout` only deletes the local token. To revoke it for good: Tempo → Settings → API Integration → Revoke.

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| Not configured / not logged in | `tempo login` was never run | Run `tempo login` |
| Token expired, revoked or wrong | Token expired or revoked | Create a new token, run `tempo login` |
| `HTTP 403` scope error | The token lacks the scope for that command | Create a token with the needed scope |
| "Tempo needs a numeric issue id" | A key like `PROJ-8` was passed | Convert the key to its id (see *Log time*) |
| Unknown log type value | Log type typed wrong | Check the values with `tempo attrs` |

## Limitations

- Shows issue ids only, not keys or titles (that is Jira's data).
- Does not read Tempo "activities" (the suggestion blocks on the Tempo calendar), only plans and worklogs.
- Not supported yet: editing or deleting worklogs, submitting or approving periods.

## Project layout

```text
tempo-cli/
├── tempo                         # the CLI (Python 3.8+, standard library only)
├── claude-settings.example.json  # Claude Code permission rules
├── tests/test_tempo.py           # offline tests (no network calls)
├── README.md
└── .gitignore

~/.config/tempo/                  # created on login, NOT in the repo
├── config.json                   # API URL + accountId
└── token                         # Tempo API token (600)
```

Run the tests:

```bash
cd ~/tempo-cli && python3 -I -m unittest discover -s tests -v
```
