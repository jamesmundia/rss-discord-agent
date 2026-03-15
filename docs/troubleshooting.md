# Troubleshooting

## Discord says "The application did not respond"

1. Confirm Interactions URL is exact and has no trailing slash:
   - `https://<api-id>.execute-api.<region>.amazonaws.com/v1/discord/interactions`
2. Confirm commands are registered for the same app + guild.
3. Check interaction Lambda logs:

```bash
aws logs tail '/aws/lambda/<DiscordInteractionsFunctionName>' --since 10m --format short
```

## Slash commands do not appear

1. Re-register commands with guild scope:

```bash
./scripts/register_discord_commands.sh <application_id> <bot_token> <guild_id>
```

2. Ensure app install scopes include:
   - `bot`
   - `applications.commands`

## Aggregator runs but Discord messages are not posted

1. Verify feed channel webhook URL is current (webhooks can be rotated/deleted).
2. Re-run deploy and update `DiscordWebhookUrl`.
3. Check aggregator result payload/logs for `discord_post`.

## SAM build fails dependency resolution

If your environment cannot reach package registries, `sam build` may fail.

Use a network-enabled environment and build from:

```bash
sam build --template-file infra/template.yaml
```

Deploy from built template:

```bash
sam deploy --template-file .aws-sam/build/template.yaml --guided
```
