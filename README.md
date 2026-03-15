# rss-agent

AI-assisted, serverless RSS aggregator for Discord.

`rss-agent` discovers and curates feeds, learns your preferences, and posts high-signal links to your Discord channel. It uses AWS Lambda + DynamoDB + API Gateway, with a Discord slash-command control plane.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-jamesmundia-FFDD00?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/jamesmundia)

## Features

- Scheduled digest delivery to Discord via webhook
- Discord slash commands for control and personalization
- Candidate feed discovery from topic prompts
- Approve/reject feed workflow stored in DynamoDB
- Preference learning via explicit `like` / `dislike` signals
- Optional Bedrock-assisted ranking

## Commands

- `/interest add|remove|list`
- `/discover topic:<...> max:<...>`
- `/feed approve|reject|list`
- `/signal signal:like|dislike title:<...> summary:<...>`
- `/run` (queue immediate digest)

## Architecture

1. `AggregatorFunction`: scheduled fetch + rank + post
2. `DiscordInteractionsFunction`: slash-command endpoint + control logic
3. `FeedbackFunction`: optional external feedback API
4. DynamoDB tables: preferences, interests, feed catalog, seen items

## Prerequisites

- AWS CLI with valid credentials
- AWS SAM CLI
- Python 3.11+
- Discord application + bot + server install

## Quick start

1. Validate AWS auth:

```bash
aws sts get-caller-identity
```

2. Deploy:

```bash
./scripts/deploy.sh
```

3. During guided deploy, set:
- `DiscordWebhookUrl` (feed output channel webhook)
- `DiscordAppPublicKey`
- `DiscordControlChannelId` (optional but recommended)
- `FeedbackSharedSecret`

4. Register slash commands:

```bash
./scripts/register_discord_commands.sh <application_id> <bot_token> <guild_id>
```

5. Set Discord Interactions Endpoint URL to stack output `DiscordInteractionsUrl`.

6. In Discord control channel, run:
- `/interest add topic:serverless ai`
- `/discover topic:serverless ai max:6`
- `/feed list status:candidate`
- `/feed approve url:<feed-url>`
- `/run`

## Local checks

```bash
python3 -m compileall src
pytest -q
sam validate --template-file infra/template.yaml
sam build --template-file infra/template.yaml
```

## Docs

- [Discord setup](docs/discord-control-setup.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Google Workspace options](docs/google-workspace-options.md)
- [Design context from article](docs/article-review.md)

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Support

If this project helps you, you can support maintenance here:  
https://www.buymeacoffee.com/jamesmundia

## Security

See [SECURITY.md](SECURITY.md) for reporting and hardening guidance.

## License

[MIT](LICENSE)
