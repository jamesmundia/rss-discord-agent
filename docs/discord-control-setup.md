# Discord control setup

This project uses Discord slash commands as the control interface.

## 1. Create/configure Discord app

1. Open Discord Developer Portal.
2. Create an application (or use your existing one).
3. In `Bot`, create bot user and copy bot token.
4. In `General Information`, copy:
   - `Application ID`
   - `Public Key`

## 2. Invite bot to your server

In OAuth2 URL generator:

- Scopes: `bot`, `applications.commands`
- Bot permissions:
  - `View Channels`
  - `Send Messages`
  - `Use Application Commands`

Invite bot to your server.

## 3. Deploy stack with Discord params

Run:

```bash
./scripts/deploy.sh
```

During guided deploy, set:

- `DiscordAppPublicKey` to your app public key
- `DiscordControlChannelId` to your private control channel ID (optional but recommended)

## 4. Set interactions endpoint

After deploy, copy CloudFormation output `DiscordInteractionsUrl`, then set:

- Discord Developer Portal -> your app -> `General Information` -> `Interactions Endpoint URL`

Use the URL exactly as output (no trailing slash).

Discord validates this endpoint with a ping interaction.

## 5. Register slash commands

Use guild registration first (instant updates):

```bash
./scripts/register_discord_commands.sh <application_id> <bot_token> <guild_id>
```

For global commands (can take longer to appear):

```bash
./scripts/register_discord_commands.sh <application_id> <bot_token> global
```

## 6. Command flow in control channel

1. `/interest add topic:serverless ai`
2. `/discover topic:serverless ai max:8`
3. `/feed list status:candidate`
4. `/feed approve url:<feed-url>`
5. `/run` to trigger immediate digest
6. `/signal signal:like title:<article title>`
