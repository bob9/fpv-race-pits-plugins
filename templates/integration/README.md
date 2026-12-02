# My integration

Sends the results of every confirmed heat to your club's results website (replace this with the system you link
to). A template for an [fpv-race-pits](https://fpv-race-pits.com) integration plugin.

## What it adds

- Results go to the website by themselves when a heat is **confirmed** (once per heat).
- **Buttons**: "Check the connection" and "Send a heat again".

## Settings

| Setting | What it does |
| --- | --- |
| API key | From your results website (Account → API keys). Secret: fpv-race-pits never shows it again. |
| Season | Sent with every result, e.g. 2026. |

## Permissions, and why

| Permission | Why |
| --- | --- |
| Reach api.example.com | to send results there — nowhere else |
| Show notifications | to tell the race director when results couldn't be sent |
| Read race data | "Send a heat again" reads that heat's results |

## Try it

In this folder, with [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it:

```sh
node --test test/
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --settings '{"apiKey": "test"}'   # refuses to go online
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --action test --settings '{"apiKey": "…"}' --allow-network
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
