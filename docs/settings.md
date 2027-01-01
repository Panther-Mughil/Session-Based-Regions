# Settings

This page lists every field of `data/sbr/enclave.json`. For complete files, see the [guide](guide.md). GUIDs starting with `1999` are made up.

Your GUIDs must be 1,000,000,000 or higher, because all of the base game's numbers are smaller. The only exceptions are `never_lock`, base-game `population_levels` values and base-game switches. You also can't use SBR's own numbers, 2001229800 to 2001229999. The file can be up to 262,144 bytes.

SBR checks the file strictly. One mistake refuses the whole file, and the log lists every mistake with its key and value.

## Fields

### sbr_enclave_format
Required. The version of the file format, which is always 3.

```json
"sbr_enclave_format": 3
```

### mod_id
Required. It must match the `ModID` in the `modinfo.json` next to your `data` folder. Use only letters, digits and underscores.

```json
"mod_id": "your_mod_id"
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

### about
Optional. The only notes field. SBR ignores it.

```json
"about": "My first map"
```

### population_levels
Short names for your population levels, each paired with the level's GUID. These names are used by `open_at_population`, `open_when_all` and `roads`. A level can be your own GUID or a base-game population level number; the base-game numbers are in the [guide](guide.md#base-game-population-levels). Base-game levels are shared and never claimed, locked or opened by SBR.

```json
"population_levels": { "settler": 1999000001, "farmer": 15000000 }
```

### tabs
Your menu tabs. Listing a tab here doesn't open it, so add it to an opening list as well.

```json
"tabs": [1999000010]
```

### open_at_start
Things that are open as soon as you visit.

```json
"open_at_start": [1999000020]
```

### open_at_population
Things that open once you've had a certain number of people in a level. The count is the highest number ever reached in that level.

```json
"open_at_population": [{ "level": "settler", "count": 100, "items": [1999000030] }]
```

### open_by_switch
Things that open while the game reports the switch asset as unlocked. The switch can be a FeatureUnlock of your own or a base-game number. A mod's own switch belongs to one Enclave; base-game switches are shared and never locked or opened by SBR.

```json
"open_by_switch": [{ "switch": 1999000003, "items": [1999000050] }]
```

### open_when_all
Things that open once every condition in `needs` is met. At least 2 conditions are required, a mix of population levels and switches:

```json
"open_when_all": [
  { "needs": [ { "level": "settler", "count": 100 }, { "switch": 1999000003 } ], "items": [1999000060] }
]
```

### open_by_trigger
Things that your own trigger unlocks. SBR leaves them alone inside your Enclave, but it locks them in other Enclaves and cannot open them again, so your trigger must repeat on that map with a session condition and a reset. Otherwise use `open_by_switch`.

```json
"open_by_trigger": [1999000070]
```

### never_lock
Things SBR never locks and never opens, such as goods, goods lists and fertilities. Use it only for goods and similar things, never for buildings or tabs: all Enclaves share one menu, and a tab shows on every Enclave as long as one building in it is open. Any number of Enclaves can list the same entry, and a shared good with a low number, like Rice (1440200), is fine here. Creative mode does not open these entries.

```json
"never_lock": [1999000040, 1440200]
```

### roads
Controls when SBR's roads open. Set each one to "start", "never", or a level and a count.

```json
"roads": { "dirt_road": "start", "quay": { "level": "settler", "count": 100 }, "canal": "never" }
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
Things that add-ons aren't allowed to remove. If you leave this out, your `tabs` and `open_at_start` entries are protected. If you include it, only the entries you list are protected.

```json
"protected": [1999000010, 1999000020]
```

## Rules

- In creative mode, everything in your opening lists is open, except `never_lock` entries.
- Each item goes in one opening list. Tabs are the exception: a tab goes in `tabs` and in the list that opens it.
- If two mods use the same session or item, the mod whose `ModID` comes first alphabetically wins.
- Unknown fields, old field names, a null in a list and a repeated JSON key refuse the file.

## Add-on files

Other modders can change your Enclave with an add-on, and they don't need anything from you to do it. Their mod includes one file, `data/sbr/addons.json`. Any number of mods can bring one, and one file may serve several Enclaves:

```json
{
  "sbr_enclave_format": 3,
  "enclaves": {
    "your_mod_id": {
      "sbr_enclave_format": 3,
      "add": { "open_at_start": [1999500010] },
      "change": [{ "item": 1999000030, "rule": "start" }],
      "remove": [1999000031]
    }
  }
}
```

The key under `enclaves` is the `ModID` of the Enclave mod. A section accepts the same strict checks as an Enclave file; one mistake refuses that section for that Enclave, and the Enclave still loads. If the Enclave is not installed, the section is ignored with one info line in the log.

- `add` accepts `population_levels`, `tabs`, `open_at_start`, `open_at_population`, `open_by_switch`, `open_when_all`, `never_lock` and `open_by_trigger`.
- `change` gives an existing entry a new rule: `"start"`, `{ "level": "...", "count": N }`, `{ "switch": GUID }` or `{ "needs": [...] }`.
- `remove` hides entries for as long as the add-on is installed.

Add-ons haven't been tested in game yet.
