# Settings

This page lists every field of `data/sbr/enclave.json`. For complete files, see the [guide](guide.md). GUIDs starting with `1999` are made up.

Your GUIDs must be 1,000,000,000 or higher, because all of the base game's numbers are smaller. The only exception is `tier_good`. You also can't use SBR's own numbers, 2001229800 to 2001229999. The file can be up to 262,144 bytes.

## Fields

### sbr_enclave_format
Required. The version of the file format, which is always 2.

```json
"sbr_enclave_format": 2
```

### session
Required. The GUID of your session.

```json
"session": 1999000000
```

### name
Required. It only shows up in the log.

```json
"name": "Example Isle"
```

### mod_id
Optional. If you include it, it must match the `ModID` in the `modinfo.json` next to your `data` folder. Use only letters, digits and underscores.

```json
"mod_id": "your_mod_id"
```

### host
A leftover from older versions. Leave it out, or set it to mod1.

```json
"host": "mod1"
```

### tiers
Short names for your population levels, each paired with the level's GUID. The `population` and `network` fields use these names.

```json
"tiers": { "settler": 1999000001 }
```

### tabs
Your menu tabs. Listing a tab here doesn't open it, so add it to `start` or `population` as well.

```json
"tabs": [1999000010]
```

### start
Things that are open as soon as you visit.

```json
"start": [1999000020]
```

### entry
Works exactly like `start`, in case you'd like to keep your lists sorted.

```json
"entry": [1999000022]
```

### population
Things that open once you've had a certain number of people in a tier.

```json
"population": [{ "tier": "settler", "count": 100, "guids": [1999000030] }]
```

### tier_good
Things SBR never locks, such as goods, goods lists, fertilities and population groups. Leave out the population levels you already named in `tiers`, or the log shows a `duplicate_guid` warning. The game unlocks them as usual, and creative mode opens them too. Several Enclaves can list the same entry, and a shared good with a low number, like Rice (1440200), is fine here.

```json
"tier_good": [1999000040, 1440200]
```

### own_trigger
Things that your own trigger unlocks. SBR leaves them alone inside your Enclave, but it locks them in other Enclaves and can't bring them back afterward. Each one adds an `own_trigger_unremembered` warning to the log, so use `flags` if you can.

```json
"own_trigger": []
```

### flags
Things opened by a FeatureUnlock of your own, which is an on/off switch stored in the save. They stay open while the switch is on. Don't list them under `own_trigger` as well.

```json
"flags": [{ "flag": 1999000003, "guids": [1999000050] }]
```

### network
Controls when SBR's roads open. Set each one to "start", "never", or a tier and a count.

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

You don't list the two quay streets here. Enclave Quay Street (2001229804) and Enclave Snow Quay Street (2001229808) appear by themselves when a road goes over water.

### protected
Things that add-ons aren't allowed to remove. If you leave this out, your `tabs` and `start` entries are protected. If you include it, only the entries you list are protected.

```json
"protected": [1999000001, 1999000020]
```

### keep_visible
Old field. It has no effect on the menu anymore, so leave it out. GUIDs listed here still count as used.

```json
"keep_visible": [1999000060]
```

### about, mod_name, region
SBR ignores these, so you can use them for notes.

```json
"about": "My first map"
```

## Rules

- In creative mode, everything in your lists is open.
- Each GUID goes in one list. Tabs are the exception: a tab goes in `tabs` and in the list that opens it.
- If two mods use the same session or GUID, the mod whose `ModID` comes first alphabetically wins.
- SBR ignores fields it doesn't know and notes them in the log.

## Add-on files

Other modders can change your Enclave with an add-on, and they don't need anything from you to do it. Their mod includes a `data/sbr/addons.json` file:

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

The key under `enclaves` is the `ModID` of the Enclave mod.

- `add` accepts `tiers`, `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible` and `flags`.
- `change` gives an existing entry a new rule: `"start"`, a tier and count, or a `flag`.
- `remove` hides entries for as long as the add-on is installed.

Instead, you can use one file per Enclave, named `data/sbr/addons/your_mod_id.json`. Add-ons haven't been tested in game yet.
