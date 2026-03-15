# Google Workspace integration options

These are optional layers that work well with the AWS core system.

## Option 1: Google Apps Script digest mirror

- Trigger Apps Script daily.
- Pull latest selected links from a lightweight API endpoint or S3 object.
- Send a summary email to your Gmail inbox.

Use when you want email-based review in addition to Discord.

## Option 2: Google Form -> preference feedback

- Build a simple Form with:
  - `item_id`
  - `signal` (`like` / `dislike`)
  - optional notes
- Apps Script webhook forwards responses to `/feedback`.

Use when you want feedback without Discord bot complexity.

## Option 3: Google Sheet as curation board

- Store candidate links, score, and decision state.
- Use Apps Script to sync accepted links back into feed allowlists or keyword boosts.

Use when you want semi-manual control while training preferences.

## Security notes

- Keep webhook/API URLs in Script Properties, not sheet cells.
- Use per-service least-privilege IAM/API keys.
- If exposing feedback endpoint publicly, protect it with a shared secret header.
