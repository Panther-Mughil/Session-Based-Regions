# Settings

Every field of `data/sbr/enclave.json`. The [guide](guide.md) shows whole files. GUIDs starting with `1999` are made up.

A GUID must be 1,000,000,000 or higher, because the base game's numbers are all smaller. `tier_good` is the one exception. SBR's own numbers, 2001229800 to 2001229999, can't be used. The file may be up to 262,144 bytes.

## Fields

### sbr_enclave_format
Needed. The file version, always 2.

```json
"sbr_enclave_format": 2
```

### session
Needed. The GUID of your session.

```json
"session": 1999000000
```

### name
Needed. Only used in the log.

```json
"name": "Example Isle"
```

### mod_id
If you write it, it must match the `ModID` in the `modinfo.json` next to your `data` folder. Letters, digits and underscores only.

```json
"mod_id": "your_mod_id"
```

### host
Old field. Leave it out, or write mod1.

```json
"host": "mod1"
```

### tiers
Your short names for population levels, each with the level's GUID. `population` and `network` use these names.

```json
"tiers": { "settler": 1999000001 }
```

### tabs
Your menu tabs. Listing a tab here doesn't open it, so put it in `start` or `population` too.

```json
"tabs": [1999000010]
```

### start
Open as soon as you visit.

```json
"start": [1999000020]
```

### entry
Works just like `start`. Use it if you like to sort your list.

```json
"entry": [1999000022]
```

### population
Open once you've had this many people of a tier.

```json
"population": [{ "tier": "settler", "count": 100, "guids": [1999000030] }]
```

### tier_good
Things SBR never locks. The game unlocks them as usual, though creative mode opens them too. Use it for goods, goods lists, fertilities, population levels and groups. Several Enclaves can list the same one, and a shared good with a small number like Rice (1440200) is fine here.

```json
"tier_good": [1999000040, 1440200]
```

### own_trigger
Things your own trigger unlocks. SBR leaves them alone inside your Enclave but locks them in other Enclaves, and can't bring them back. Each one puts an `own_trigger_unremembered` warning in the log, so use `flags` if you can.

```json
"own_trigger": []
```

### flags
Things opened by your own FeatureUnlock (a yes or no switch kept in the save). While the switch is on, they're open. Don't list them under `own_trigger` as well.

```json
"flags": [{ "flag": 1999000003, "guids": [1999000050] }]
```

### network
When SBR's roads open. Each one is "start", "never", or a tier and a count.

```json
"network": { "dirt_road": "start", "quay": { "tier": "settler", "count": 100 }, "canal": "never" }
```

| Name | What you get | If left out |
|---|---|---|
| `dirt_road` | Enclave Dirt Road (2001229801) | start |
| `brick_road` | Enclave Paved Street (2001229802) | start |
| `snow_road` | Enclave Snow Road (2001229807) | never |
| `quay` | Enclave Quay (2001229803) | never |
| `railway` | Enclave Railway (2001229805) | never |
| `canal` | Enclave Canal (2001229806) | never |

The two quay streets, Enclave Quay Street (2001229804) and Enclave Snow Quay Street (2001229808), appear when a road goes over water. They don't go in this file.

### protected
Things an add-on may not remove. Without it, your `tabs` and `start` are protected. If you write it, only what you list is.

```json
"protected": [1999000001, 1999000020]
```

### keep_visible
Old field. It's accepted and does nothing.

```json
"keep_visible": [1999000060]
```

### about, mod_name, region
Ignored. Use them as notes.

```json
"about": "My first map"
```

## Rules

- In creative mode, everything in your lists is open.
- A GUID goes in one list only. The exception is a tab, which is in `tabs` and one more.
- If two mods use the same session or GUID, the `ModID` that sorts first wins.
- Unknown fields are ignored and logged.

## Add-on files

Another mod can change your Enclave without asking you. It ships `data/sbr/addons.json`:

```json
{
  "sbr_enclave_format": 2,
  "enclaves": {
    "your_mod_id": {
      "add": { "start": [1999500010] },
      "change": [{ "guid": 1999000030, "rule": "start" }],
      "remove": [1999000031]
    }
  }
}
```

The name under `enclaves` is the Enclave mod's `ModID`.

- `add` takes `tiers`, `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible` and `flags`.
- `change` gives an item a new rule: `"start"`, a tier and count, or a `flag`.
- `remove` hides items while the add-on is installed.

One file per Enclave also works, at `data/sbr/addons/your_mod_id.json`. Add-ons are not tested in game yet.
