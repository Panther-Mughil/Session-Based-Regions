# Settings

This page lists every field of `data/sbr/enclave.json`, the file that tells SBR which things are yours. For a first file, see the [guide](guide.md). A GUID is the number that names one thing in the game; GUIDs starting with `1999` are made up.

Your GUIDs must be 1,000,000,000 or higher, because all of the base game's numbers are smaller. The only exceptions are these:

- `never_lock` also takes base-game numbers of any length.
- `population_levels` and switches also take base-game numbers.

You can't use SBR's own numbers, 2001229800 to 2001229999. The file can be up to 262,144 bytes.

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
Required. The GUID of your session (your map). See [Your map](map.md).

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
Things that open once you've had a certain number of people in a level. The count is the highest number ever reached in that level. If your own trigger also opens the item, [keep the level and count the same](population.md#keep-the-numbers-the-same).

```json
"open_at_population": [{ "level": "settler", "count": 100, "items": [1999000030] }]
```

### open_by_switch
Things that open once the game reports the switch asset as unlocked. A switch is a `FeatureUnlock` asset, a yes-or-no flag; the [guide](guide.md#which-condition-should-i-use) shows one. It can be yours or a base-game number. Your own switch belongs to one Enclave; base-game switches are shared and never locked or opened by SBR. SBR never closes the items again on your own map. Not tested in game yet.

```json
"open_by_switch": [{ "switch": 1999000003, "items": [1999000050] }]
```

### open_when_all
Things that open once every condition in `needs` is met. At least 2 conditions are required. Each is either a level with a count, or a switch. Not tested in game yet.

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
Things SBR never locks and never opens, such as goods, goods lists and fertilities (what can grow on an island). Use it only for goods and similar things, never for buildings or tabs: all Enclaves share one menu, and a tab shows on every Enclave as long as one building in it is open. An entry listed here by any mod is never locked anywhere.

Any number of Enclaves can list the same entry, and base-game goods of any length, such as Bananas (120041) or Rice (1440200), are fine here. An entry can't also be in an opening list. Creative mode does not open these entries either. If one needs unlocking, your own trigger does it: see [People and buildings](population.md#creative-mode).

```json
"never_lock": [1999000040, 1440200]
```

### roads
Controls when SBR's roads open. Set each one to "start", "never", or a level and a count (the count must be above 0).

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

You don't list the two quay streets here. Enclave Quay Street (2001229804) and Enclave Snow Quay Street (2001229808) appear by themselves when a road goes along a quay, through lines in your [region card](map.md#region-card).

### protected
Things that add-ons (see below) aren't allowed to remove. If you leave this out, your `tabs` and `open_at_start` entries are protected. If you include it, only the entries you list are protected.

```json
"protected": [1999000010, 1999000020]
```

## Rules

- In creative mode, everything in your opening lists is open, and every road except those set to "never". `never_lock` entries are not opened.
- Each item goes in one opening list. Tabs are the exception: a tab goes in `tabs` and in the list that opens it.
- If two mods use the same session, the mod whose `ModID` comes first alphabetically wins, and the other file is not used.
- If two mods use the same item, the later mod loses only that item, and the log says `entry_refused:duplicate_guid`. A building can't belong to two Enclaves.
- If the same `ModID` is installed twice, the higher version is read.
- SBR can't tell whether a GUID exists, so check your numbers yourself.

## Why a file is refused

The log names the key, the value and one of these reasons. A [sample log is in the guide](guide.md#a-refused-file). After 20 reasons, one line says how many are left out.

| Reason | What is wrong |
|---|---|
| `bad_json` | Not valid JSON. The line number is given. Comments and trailing commas are not allowed. |
| `too_large` | The file is over 262,144 bytes. It shows inside `bad_json`. |
| `not_object` | The file is not one `{ ... }` block. |
| `duplicate_key` | The same field is written twice. |
| `old_format`, `bad_format`, `unsupported_format` | `sbr_enclave_format` must be the number 3. |
| `missing_field` | A required field is missing. |
| `old_key` | An older field name. The line gives the new one. |
| `removed_key` | A field that no longer exists. Delete it. |
| `unknown_key`, `unknown_road` | A misspelt or invented name. |
| `mod_id_mismatch` | `mod_id` is not the `ModID` in your `modinfo.json`. |
| `bad_name`, `bad_about` | The text is empty or not text. |
| `base_game_guid` | A number below 1,000,000,000 where only your own are allowed. |
| `bad_guid` | Not a usable GUID: fewer than seven digits outside `never_lock`, or one of SBR's own numbers. |
| `null_value`, `null_in_list` | `null` is written where a value belongs. |
| `bad_list`, `bad_row`, `bad_roads`, `bad_population_levels` | Wrong shape, such as a number where a list belongs. |
| `bad_level_name` | A level name may use letters, digits and underscores, and can't start with a digit. |
| `bad_level`, `unknown_level` | A row uses a level name that is not in `population_levels`. |
| `bad_count` | A count must be a whole number above 0. |
| `too_few_needs`, `bad_need` | `open_when_all` needs two or more conditions of the right shape. |
| `duplicate_guid` | Listed twice, or in two lists. |
| `tab_not_opened` | A tab is in `tabs` but in no opening list. |
| `opens_nothing` | The file opens nothing at all. |
| `bad_add`, `bad_enclaves`, `bad_change_rule`, `bad_adds_to`, `adds_to_mismatch` | Add-ons only: that part has the wrong shape or names the wrong Enclave. |
| `item_not_in_enclave` | Add-ons only: `change` or `remove` names something the Enclave does not list. |

If the log does not mention your mod at all, SBR found no file: check the path `data/sbr/enclave.json`, that the folder has a `modinfo.json`, and that your mod and SBR are both loaded. A line `enclave_scan_skip ... no_mod_loader_log` means SBR could not find the mod loader's own log, so it read nothing.

## A real file, shortened

This is a short cut of the Land of Harvests file. In the real file `mod_id` is `land_of_harvests`. The numbers are the map Marudia (2001202000), its two levels Uzhavar (2001202021) and Vanigar (2001202031), two menu tabs (2001202150 Uzhavar, 2001202151 Vanigar), the Uzhavar Residence (2001202104), and the goods Rice (1440200) and Palm Leaves (1888999915). The other numbers are its own buildings.

```json
{
  "sbr_enclave_format": 3,
  "mod_id": "your_mod_id",
  "session": 2001202000,
  "name": "Marudia",
  "population_levels": { "uzhavar": 2001202021, "vanigar": 2001202031 },
  "tabs": [2001202150, 2001202151],
  "open_at_start": [2001202150, 2001202102, 2001202104],
  "open_at_population": [
    { "level": "uzhavar", "count": 50, "items": [2001202160, 2001202161] },
    { "level": "vanigar", "count": 1, "items": [2001202151, 2001202145] }
  ],
  "never_lock": [1440200, 1888999915],
  "roads": {
    "dirt_road": "start",
    "brick_road": "start",
    "quay": "start"
  }
}
```

## Add-on files

Other modders can change your Enclave with an add-on, and they don't need anything from you to do it. Their mod includes one file, `data/sbr/addons.json`, next to its own `modinfo.json`. Any number of mods can bring one, and one file may serve several Enclaves:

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

The key under `enclaves` is the `ModID` of the Enclave mod. A section is checked as strictly as an Enclave file; one mistake refuses that section for that Enclave, and the Enclave still loads. A mistake outside the sections refuses the whole add-on file. If the Enclave is not installed, the section is ignored with one line in the log. A working section writes `enclave_addon_ok`.

Besides `add`, `change` and `remove`, a section may have `about`, `mod_id` (the add-on's own `ModID`) and `adds_to` (the Enclave's `ModID` again).

- `add` accepts `population_levels`, `tabs`, `open_at_start`, `open_at_population`, `open_by_switch`, `open_when_all`, `never_lock` and `open_by_trigger`.
- `change` gives an existing entry a new rule: `"start"`, `{ "level": "...", "count": N }`, `{ "switch": GUID }` or `{ "needs": [...] }`.
- `remove` locks entries for as long as the add-on is installed. Protected entries can't be removed.
- If two add-ons change the same entry, only the first by `ModID` counts.
- An add-on can't change `roads` or `protected`.

Add-ons haven't been tested in game yet.
