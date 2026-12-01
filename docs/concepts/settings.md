# Settings

Describe your settings in `plugin.json` → `settings` (a small JSON Schema) and fpv-race-pits draws the form in
**Settings → Plugins → the plugin → Settings**, checks what people type, and hands the values to your plugin.

```json
"settings": {
  "type": "object",
  "x-order": ["webhookUrl", "onlyFinals", "heading", "rows", "highlight"],
  "required": ["webhookUrl"],
  "properties": {
    "webhookUrl": { "type": "string", "format": "password", "title": "Discord webhook address",
                    "description": "Discord: channel settings → Integrations → Webhooks → Copy webhook URL.",
                    "pattern": "^https://(discord|discordapp)\\.com/api/webhooks/" },
    "onlyFinals": { "type": "boolean", "title": "Only post finals", "default": false },
    "heading":    { "type": "string", "title": "Heading", "default": "Podium", "maxLength": 80 },
    "rows":       { "type": "integer", "title": "Rows", "default": 8, "minimum": 3, "maximum": 30 },
    "highlight":  { "type": "string", "title": "Highlight", "enum": ["personal-best", "none"],
                    "x-enumNames": ["Personal bests", "Nothing"], "default": "personal-best" }
  }
}
```

| Keyword | Use |
| --- | --- |
| `type` | `string`, `number`, `integer`, `boolean`, `array`, `object` (the root is always `object`) |
| `title`, `description` | the label and the help under it — write them for a race director |
| `default` | used until someone changes it |
| `enum` + `x-enumNames` | a list to pick from, with readable names |
| `minimum`, `maximum`, `minLength`, `maxLength`, `pattern` | limits the form checks |
| `format` | `password` (a secret), `uri`, `color`, `multiline`, `serial-port`, `file`, `directory`, `hostname` |
| `writeOnly: true` | a secret, like `format: "password"` |
| `required` | must be filled in |
| `x-order` | the order of the fields |
| `items`, `minItems`, `maxItems` | lists |

## Secrets

API keys, tokens and webhook addresses are settings with `"format": "password"` (or `"writeOnly": true`). The app
stores them, never shows them again (the API returns `••••••••`; sending that back keeps the stored value), and gives
the real value only to your plugin. A secret can't have a `default`, and secrets never go in the plugin's files —
the registry refuses anything that looks like a key or a webhook address.

## Reading them

```js
p.settings.rows                       // JavaScript: the current values (defaults applied)
p.onSettingsChanged(async (s) => …)   // when someone saves the form
```
```python
p.settings.get("rows", 8)
@p.on_settings_changed
def changed(s): ...
```
```go
var s struct{ Rows int `json:"rows"` }
_ = p.Settings(&s)
p.OnSettingsChanged(func(raw json.RawMessage) { … })
```

A plugin can change its own settings too (`p.setSettings({…})`, validated like the form). Settings survive updates;
they're removed with the plugin.
