# Lichess Tournament Automation

**Nine chess tournaments a week, created, verified and announced without filling in a single form.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-scheduled-2088FF?logo=githubactions&logoColor=white)
![Lichess API](https://img.shields.io/badge/Lichess-API-000000?logo=lichess&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-Bot_API-26A5E4?logo=telegram&logoColor=white)

I built this for [Club de Ajedrez Lucyana](https://lichess.org/team/ie-lucyana), a school chess club that runs a tournament every weekday and four more every weekend. It has been creating them since August 2026.

## The problem

Every tournament meant filling in the Lichess form by hand: name and serial number, time control, duration, variant, start date, team restriction and description. That is nine forms a week, followed by copying each link into a WhatsApp announcement.

![Manual tournament form on Lichess](docs/images/manual-form.png)

## What changed for me

| Before | After |
|---|---|
| Nine forms filled in by hand every week | A scheduled workflow runs twice a week |
| Tracking the next tournament number myself | Numbers are calculated from the date |
| Copying links one by one into a message | A ready-to-paste announcement arrives on Telegram |
| Risk of duplicates or a missed tournament | Existing tournaments are checked first; new ones are verified |
| No history of what was created | Every run is logged and committed to the repository |

### Time saved

By hand, creating one tournament took **2 to 3 minutes**, plus about 1 minute to write each announcement from a template (two a week). Now the announcement arrives ready, and posting it takes **3 to 5 seconds**.

| | Manual | Automated | Saved |
|---|---|---|---|
| Per week (9 tournaments, 2 announcements) | 20 to 29 min | 6 to 10 s | over 99% |
| Per year (52 weeks) | 17 to 25 h | 5 to 9 min | about 17 to 25 h |

The creation itself runs on GitHub Actions servers, so my computer can be off.

### The result

Tournaments on the team page, each with its own format:

![Tournaments created on the Lichess team page](docs/images/lichess-tournaments.png)

A real run, with each tournament created and verified:

![GitHub Actions run log](docs/images/workflow-run.png)

The Telegram bot delivers the status report and the announcement, ready to copy:

![Telegram bot sending the report and announcement](docs/images/telegram-bot.png)

## How it works

```
GitHub Actions (cron or manual run)
        |
        v
crear_torneos.py
        |-- 1. read the team's existing tournaments   (Lichess API)
        |-- 2. create only the missing ones           (Lichess API)
        |-- 3. verify each new tournament and number  (Lichess API)
        |-- 4. send the report and announcement       (Telegram)
        `-- 5. append to registro/torneos.md          (commit)
```

## Weekly schedule (Lima time)

| Day | Start | Type | Clock | Length |
|---|---|---|---|---|
| Monday to Friday | 20:00 | Classical | 30+0 | 150 min |
| Saturday | 17:00 | Blitz | 3+0 / 5+0, alternating weekly | 60 min |
| Saturday | 19:00 | Chess960 | 4+0 | 45 min |
| Sunday | 17:00 | Rapid | 10+0 | 60 min |
| Sunday | 19:00 | Bullet | 1+0 | 45 min |

The workflow runs on **Sunday** (next week's classical games) and **Friday** (the weekend), at 13:00 UTC / 08:00 Lima.

## Engineering decisions

- **Stateless numbering.** `number = anchor + weeks_elapsed * 9 + position`. No database, and a late or repeated run gets the same number.
- **Safe to re-run.** A tournament that already exists is reused, not recreated. If the team list cannot be read, nothing is created.
- **Explicit start times.** GitHub's cron can start hours late, so each tournament is sent with its exact `startDate`.
- **Failures are visible.** One failed tournament does not stop the others. Errors are reported on Telegram and the run turns red.
- **No credentials in the code.** Tokens and the group invite are read from GitHub Secrets.

## Setup

1. Fork the repository and edit the constants at the top of `crear_torneos.py` (team, names, schedule).
2. Add these under **Settings > Secrets and variables > Actions**:

| Secret | Purpose |
|---|---|
| `LICHESS_TOKEN` | Lichess token with the `tournament:write` scope only |
| `TELEGRAM_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | Chat that receives the messages |
| `WHATSAPP_LINK` | Optional group invite, without `https://` |

3. Enable GitHub Actions, then open **Actions > Torneos Lucyana > Run workflow** with *simulate* checked.

### Run locally

```bash
pip install requests==2.32.4
python crear_torneos.py semana --dry-run   # weekdays
python crear_torneos.py finde --dry-run    # weekend
```

## Limitations and next steps

- Duplicate detection matches the tournament number against the team's 100 most recent arenas.
- Announcements are pasted into WhatsApp by hand.
- Next: a Telegram command bot, so other organisers can trigger runs without a GitHub account. The workflow already accepts `repository_dispatch` events.

## Author

**Patrick J. Melo Ramos** ([@patrickmelorr-lang](https://github.com/patrickmelorr-lang))
