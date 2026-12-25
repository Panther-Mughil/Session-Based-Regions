# The Enclave file

This guide is for mod makers who have never used Session Based Regions (SBR). It describes SBR 1.0.3, which has been tested in creative mode only.

## What an Enclave is

An **Enclave** is a session (a separate map you travel to) that your mod adds. Since SBR 1.0.3 every Enclave lives on the game's unused region slot **Mod1**. It has its own buildings and its own build menu.

The game gives every session in a region the same build menu. SBR changes that:

- Inside your Enclave, its earned items are shown. Other Enclaves' items are locked.
- Outside every Enclave (a vanilla region or the world map) SBR writes nothing.
- When only one Enclave is installed, there is nothing to lock from another Enclave.
- Earned progress is remembered per Enclave across trips and reloads: the start and entry lists, the highest population each tier has ever reached, and any item that was unlocked when it had to be locked for another Enclave.
- In creative mode every item the Enclave lists is open.

SBR does not make your buildings or menu tabs. Your mod adds them to the Mod1 construction menu itself. The Enclave file tells SBR which of them belong to your Enclave.

## Quick start

### 1. Put the file in your mod

```
YourMod/
  modinfo.json
  data/sbr/enclave.json
  session_based_regions/      <- SBR, see step 3
```

The file goes in `data/sbr/` inside a folder that has its own `modinfo.json` and is loaded by the mod loader. A nested sub-mod works too. The name must be exactly `enclave.json`.

### 2. Write the file

This is a small working file. Every GUID in this guide that starts with `1999` is a **placeholder**. Replace it with your own.

<!-- example: minimal -->
```json
{
  "sbr_enclave_format": 2,
  "session": 1999000000,
  "name": "Example Isle",
  "tabs": [1999000010],
  "start": [1999000010, 1999000020, 1999000021]
}
```

It names your session, one menu tab and two buildings. All three items are open from your first visit.

### 3. Bundle SBR

Players do not install SBR on its own. Download `Session_Based_Regions_<version>.zip` from the Releases page. Unpack its contents into a folder called `session_based_regions` inside your mod. Add `session_based_regions` to `ModDependencies` and `LoadAfterIds` in your `modinfo.json`. If several mods carry SBR, the loader keeps the highest version.

### 4. Check that it was accepted

Start the game, load a save, and open `SBR2_log.txt`. It is in the game's `logs` folder. If SBR cannot write there, it uses `Documents/Anno 1800/logs`. Look for lines like these:

```
2026-01-01 12:00:00 | sbr | enclave_ok mod=your_mod_id session=1999000000 name=Example Isle region=Mod1 content=3
2026-01-01 12:00:00 | sbr | enclave_scan loaded=1 accepted=1 skipped=0 addons=0
```

`enclave_ok` means the file was accepted. `content` is the number of different GUIDs in your unlock lists and `tabs`. `enclave_skip` means the whole file was refused. `enclave_warn` means the file was accepted but part of it was ignored. See [Problems](#problems).

`enclave_ok` does not prove that your item GUIDs exist or are the right kind. SBR does not read asset XML at runtime, so check your GUIDs against your mod's assets yourself before release (see the checklist).

## How the file works

The file is plain JSON, read as data and never run. It cannot contain comments. It may be up to 262,144 bytes.

A **GUID** may be written as a number or as a string of digits. It must be **1,000,000,000 or higher** (the base-game GUIDs are all smaller). A GUID below 1,000,000,000 is refused with `base_game_guid`. In `tier_good` only, a shared submod good may keep an older number, such as shared Rice (1440200); list it only when your mod or a shared submod defines it. GUIDs from 2001228000 to 2001228499 (SBR's shared Mod1 band) and from 2001229950 to 2001229999 (SBR's own block) are reserved and refused.

## Fields

| Field | Type | Needed? | Default |
|---|---|---|---|
| `sbr_enclave_format` | number | required | none |
| `session` | GUID | required | none |
| `name` | string | required | none |
| `host` | string | optional | Mod1 |
| `mod_id` | string | optional | your mod's `ModID` |
| `tiers` | object | needed for counts | empty |
| `tabs` | list of GUIDs | optional | empty |
| `start` | list of GUIDs | optional | empty |
| `entry` | list of GUIDs | optional | empty |
| `population` | list of objects | optional | empty |
| `tier_good` | list of GUIDs | optional | empty |
| `own_trigger` | list of GUIDs | optional | empty |
| `network` | object | optional | dirt road and brick road from the start, the rest closed |
| `keep_visible` | list of GUIDs | optional | empty |
| `about`, `mod_name`, `region` | any | optional | ignored |

Any other field is ignored, with an `unknown_field` warning. `network_style` is not a field: Mod1 has one Old World street set. A file that still carries `network_style` gets the `unknown_field:network_style` warning at runtime and the field is ignored.

### `sbr_enclave_format`

The version of the file format. Write `2`. A `1` file is refused with `unsupported_format:1`. SBR also accepts the names `format_version` and `format`.

```json
"sbr_enclave_format": 2
```

### `session`

The GUID of your session asset. SBR checks that it is a GUID of 1,000,000,000 or more. SBR does not read asset XML, so it does not check that a session asset exists or has the `Session` template. In game, this decides where your rules apply.

```json
"session": 1999000000
```

### `name`

A non-empty name. It is used in the log. It does not change any text in the game.

```json
"name": "Example Isle"
```

### `host`

Optional, kept only for files that already have it. Since SBR 1.0.3 every Enclave lives on Mod1, and SBR does not read a host from the session asset or its `RegionID`.

| Value | Result |
|---|---|
| left out | accepted (Mod1) |
| `"mod1"` | accepted |
| `"Mod1"` | accepted |
| anything else | refused with `unknown_host` |

```json
"host": "mod1"
```

### `mod_id`

If you write it, it must be exactly the `ModID` in the `modinfo.json` of the folder that holds the file. Only letters, digits and underscores are allowed. If your `ModID` has other characters, leave this field out.

```json
"mod_id": "your_mod_id"
```

### `tiers`

Your names for population levels, each with the GUID of a population level. A name starts with a letter or underscore and uses only letters, digits and underscores. `population` and `network` refer to these names. Two names cannot share a GUID.

```json
"tiers": { "settler": 1999000001, "trader": 1999000002 }
```

Use your own population levels. A base-game GUID is refused (it is below 1,000,000,000). Two Enclaves that use the same tier GUID clash.

### `tabs`

The GUIDs of your construction menu tabs. They are locked while you are inside another Enclave.

**Listing a tab here does not open it.** Also put it in `start`, `entry` or `population`. A tab is the one kind of GUID that may appear twice: once in `tabs` and once in an unlock list.

```json
"tabs": [1999000010],
"start": [1999000010]
```

### `start`

Items open from the start. SBR unlocks them when you visit the Enclave.

```json
"start": [1999000020, 1999000021]
```

### `entry`

Items opened on entering the Enclave. Works exactly like `start`. You may use the two names to sort your list.

```json
"entry": [1999000022]
```

### `population`

A list of rows. Each row has a `tier` (a name from `tiers`), a `count` (a whole number above 0) and `guids`.

```json
"population": [
  { "tier": "settler", "count": 100, "guids": [1999000030] }
]
```

In game:

- **Your mod must ship an unlock trigger for each item.** SBR asks the game for that trigger and registers it when you enter.
- SBR also checks the count on every visit. If you have ever had that many residents of that tier, the item opens at once.
- An item with no trigger does not open at the moment you reach the count. It waits for SBR's check on a later visit.
- Use the same count in the file and in your trigger.

### `tier_good`

Items that SBR never unlocks in a normal game. The game or your mod opens them, for example goods that follow a population tier. If such an item is unlocked and then locked while you are inside another Enclave, SBR remembers it as earned for your Enclave and restores it when you return.

```json
"tier_good": [1999000040]
```

### `own_trigger`

Items that your own trigger unlocks. SBR treats these exactly like `tier_good`. SBR does not register or run your trigger.

```json
"own_trigger": [1999000050]
```

### When does an item open?

| List | Normal game | Who unlocks it |
|---|---|---|
| `start` | when you visit | SBR |
| `entry` | when you visit | SBR |
| `population` | when the count is reached | your trigger, plus SBR's check |
| `tier_good` | when the game or your mod unlocks it | not SBR |
| `own_trigger` | when your trigger fires | not SBR |

In creative mode SBR opens everything in all five lists.

Each item may be in only **one** of these lists, or in `keep_visible`.

### `network`

The nine shared Mod1 Network items owned by SBR. See [The network part](#the-network-part). The three quay streets (SBR Quay Street 2001228119, SBR Enbesa Quay Street 2001228123 and SBR Arctic Quay Street 2001228124, for a road on water) are not Network items and cannot be listed here.

```json
"network": { "dirt_road": "start", "brick_road": "start", "quay": { "tier": "settler", "count": 100 }, "snow_road": "never" }
```

### `keep_visible`

A field kept from 1.0.2 for existing files; SBR 1.0.3 accepts it and does not use it. You cannot list base-game menu items or tabs. A GUID here cannot also be in an unlock list. You also cannot keep another Enclave's item this way, because two Enclaves cannot claim the same GUID.

```json
"keep_visible": [1999000060]
```

## What SBR changes in the build menu

SBR locks the items of the **other** Enclaves while you are inside one Enclave, and unlocks that Enclave's earned items. It does not hide a host region's menu and does not touch vanilla items. A building of yours that is in the Mod1 menu but not in your file is never locked or unlocked by SBR.

SBR's scripts do not change the ornament menu or ornament mode.

## The network part

SBR owns nine shared Network items on Mod1, copied from the vanilla streets. Your file sets when each one opens inside your Enclave. SBR also owns the three quay streets, SBR Quay Street (2001228119), SBR Enbesa Quay Street (2001228123) and SBR Arctic Quay Street (2001228124), which a road becomes when it is laid on water; they are never in a tab, the quick bar or your Enclave file.

It has nine names, each `"start"`, `"never"` or `{ "tier": "...", "count": N }` with a tier from your `tiers`.

| Name | Shared item | Default if left out |
|---|---|---|
| `dirt_road` | SBR Dirt Road (2001228002), ID 103 | `"start"` |
| `brick_road` | SBR Brick Road (2001228003), ID 104 | `"start"` |
| `snow_road` | SBR Snow Street (2001228115), ID 108 | `"never"` |
| `quay` | SBR Quay (2001228004), ID 105 | `"never"` |
| `railway` | SBR Rails (2001228007), ID 106 | `"never"` |
| `canal` | SBR Canal (2001228011), ID 107 | `"never"` |
| `enbesa_dirt_road` | SBR Enbesa Dirt Road (2001228120), ID 110 | `"never"` |
| `enbesa_brick_road` | SBR Enbesa Brick Road (2001228121), ID 111 | `"never"` |
| `enbesa_quay` | SBR Enbesa Quay (2001228122), ID 112 | `"never"` |

1.0.2's `paved_road` is replaced by `brick_road`. A `paved_road` entry in a format-2 file gives the warning `unknown_network_item:paved_road` and is ignored. Any other name outside the nine gives the same warning. The three Enbesa names default to `"never"`, also when missing. `network_style` is not a field; any value gives `unknown_field:network_style` and is ignored.

- With a tier and count, the item opens when the most residents of that tier you have ever had reaches the count.
- `"never"` keeps it closed inside your Enclave (normal and creative mode).
- Creative mode opens every Network item that is not `"never"`.
- The linked parts (the game's own quay bases, crossings and bridges, tagged `;Mod1`) are not menu items and have no level of their own.
- Only one crossing per road type may be valid in a region and only one rail street may be valid on Mod1: SBR Rails (2001228007) is that rail street. The Enclave's Region asset must name `<Street>2001228002</Street>`, `<QuayGroundDecal>100446</QuayGroundDecal>` and `<QuayInvisibleGroundDecal>101008</QuayInvisibleGroundDecal>`. Its `CoastGUIDReplacements` sends each road to the quay street of its own set (SBR Dirt Road 2001228002 and SBR Brick Road 2001228003 to SBR Quay Street 2001228119; SBR Snow Street 2001228115 to SBR Arctic Quay Street 2001228124; SBR Enbesa Dirt Road 2001228120 and SBR Enbesa Brick Road 2001228121 to SBR Enbesa Quay Street 2001228123) and keeps the rail rows (1010165/1010183 to 80138); a road must never point at the plain SBR Quay (2001228004). Ground decals must use the Old World pieces, not a removed copy.

## What SBR never locks

SBR does not read asset XML at runtime, so it cannot see an asset's template. The rule is by field: **an item listed in `tier_good` is never locked**. Keep goods (`Product`), goods lists (`ProductList`, `ProductStorageList`), fertilities and population assets (`PopulationGroup`, `PopulationLevel`) out of `start`, `population` and `keep_visible`, because SBR will lock them while you are in another Enclave.

Legacy `entry` lists that still name these kinds are treated like any other entry item, so SBR will lock them while you are in another Enclave. Move them to `tier_good` or out of the file before release.

## A full example

<!-- example: full -->
```json
{
  "sbr_enclave_format": 2,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "host": "mod1",
  "tiers": {
    "settler": 1999000001,
    "trader": 1999000002
  },
  "tabs": [1999000010, 1999000011],
  "start": [1999000010, 1999000020, 1999000021],
  "entry": [1999000001, 1999000022],
  "population": [
    { "tier": "settler", "count": 100, "guids": [1999000030] },
    { "tier": "trader", "count": 1, "guids": [1999000011, 1999000031] }
  ],
  "tier_good": [1999000040],
  "own_trigger": [1999000050],
  "network": {
    "dirt_road": "start",
    "brick_road": { "tier": "trader", "count": 1 },
    "quay": { "tier": "settler", "count": 100 },
    "railway": "never"
  },
  "keep_visible": [1999000060],
  "about": "Placeholder GUIDs only."
}
```

- The two tiers are your own population levels. The first one (1999000001) is also in `entry`, which is allowed.
- Tab 1999000010 and two buildings are open from the start.
- Tab 1999000011 opens with the first trader, together with building 1999000031.
- Building 1999000030 opens at 100 settlers.
- SBR leaves 1999000040 and 1999000050 to the game and your triggers.
- SBR Dirt Road and SBR Brick Road open from the start. SBR Quay opens at 100 settlers. `railway` stays closed; `canal` and `snow_road` are left out, so they stay closed too.

## Add-on files

Another mod can add its own items to your Enclave.

The file goes in the add-on mod, at `data/sbr/addons/<enclave_mod_id>.json`. `<enclave_mod_id>` is the `ModID` of the Enclave mod. SBR cannot list folders, so the name must be exact. The Enclave mod itself cannot have an add-on for its own Enclave.

| Field | Rule |
|---|---|
| `sbr_enclave_format` | required, `2` |
| `mod_id` | optional, the add-on's own `ModID` |
| `adds_to` | optional, the Enclave mod's `ModID` |
| `tiers` | optional, new tier names only |
| `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible` | optional, as above |
| `about`, `mod_name` | ignored |

Rules:

- Every GUID must be defined in the add-on mod's own `assets.xml`, written as a full `<Asset>`. SBR does not read XML at runtime, so check this yourself.
- An add-on file has no `name`, `session`, `host` or `network`; those fields are ignored with an `unknown_field` warning.
- A tier name that the Enclave already uses is refused.
- A `population` row can only use a tier declared in the add-on file itself. So an add-on **cannot** tie a building to the Enclave's own tiers. Use `start`, or `own_trigger` with your own trigger.
- A GUID that the Enclave already claims is refused.
- A refused add-on does not affect the Enclave. Add-ons are read in order of their `ModID`. If two clash, the first one wins.
- An add-on for an Enclave that is not installed, or was refused, is not read and not logged.

<!-- example: addon -->
```json
{
  "sbr_enclave_format": 2,
  "mod_id": "your_addon_id",
  "adds_to": "your_mod_id",
  "start": [1999500010],
  "own_trigger": [1999500011]
}
```

## Rules and limits

- **GUID range:** 1,000,000,000 or higher (7 to 10 digits). A GUID below 1,000,000,000 is refused with `base_game_guid`; the one exception is a shared submod good in `tier_good`. Any other badly formed GUID is `bad_guid`.
- **Reserved ranges:** 2001228000 to 2001228499 and 2001229950 to 2001229999 are refused.
- **Base game and typos:** the runtime only checks the number. SBR does not read asset XML, so check yourself that every GUID is defined in your mod, has the right template, and is not a good in a menu list. See [What SBR never locks](#what-sbr-never-locks).
- **Duplicates in one file:** a GUID can be in one unlock list or `keep_visible`, once. `tabs` is counted separately.
- **Two mods on one session:** both files are refused.
- **Two mods claiming one GUID** (tiers included): the mod whose `ModID` sorts first is kept, the other file is refused.
- **The same mod twice:** the highest version is read.
- **No row-per-GUID form:** the older format-1 row form (`format_version`, `menu`, `other` rows) is not read in format 2. Write the lists above.

## Problems

The log line reads `enclave_skip path=... mod=... reason=<token>`. SBR stops at the first problem it finds in a file.

| Reason | Meaning | Fix |
|---|---|---|
| `too_large` | file over 262,144 bytes | make it smaller |
| `bad_json` | not valid JSON | remove comments and trailing commas |
| `not_object` | the file is not a JSON object | wrap it in `{ }` |
| `missing_field:format` | no format version | add `"sbr_enclave_format": 2` |
| `missing_field:mod_id`, `:name`, `:session` | a required field is missing | add it |
| `bad_format` | the version is not a whole number of 1 or more | write `2` |
| `unsupported_format:N` | the version is not 2 (a format-1 file gives `unsupported_format:1`) | write `2` |
| `mod_id_mismatch` or `mod_id_mismatch:expected=X` | `mod_id` is badly formed or is not the folder's `ModID` | copy `ModID`, or remove `mod_id` |
| `unknown_host` | `host` is present and is not `mod1` | remove it or write `"mod1"` |
| `base_game_guid:G` | G is below 1,000,000,000 (the base-game range) | use your own GUID; shared goods belong in `tier_good` |
| `bad_guid:X` | a badly formed or reserved GUID in X (`session`, `tier:NAME`, or a list name) | use 1,000,000,000 to 9,999,999,999 outside the reserved ranges |
| `duplicate_guid:G` | G is listed twice | keep one |
| `bad_tiers` | `tiers` is not an object | use `{ "name": GUID }` |
| `bad_tier_name:X` | a tier name has a character that is not allowed | letters, digits, underscores, not starting with a digit |
| `duplicate_tier:X` | a tier name appears twice | keep one (JSON normally keeps only the last) |
| `bad_tabs`, `bad_start`, `bad_entry`, `bad_tier_good`, `bad_own_trigger`, `bad_keep_visible` | that field is not a list | use `[ ]` |
| `bad_population` | `population` is not a list | use `[ ]` |
| `bad_population_row` | a row is not an object, or `guids` is not a list | fix the row |
| `unknown_tier:X` | a row or `network` names a tier not in `tiers` | add it to `tiers` |
| `bad_count` | a count is not a whole number above 0 | fix the count |
| `bad_network` | `network` is not an object | use `{ }` |
| `bad_network:NAME` | a rule is not `"start"`, `"never"` or a tier and count | fix the rule |
| `bad_adds_to` | add-on: `adds_to` is badly formed | use the Enclave's `ModID` |
| `addon_orphan:X` | add-on: `adds_to` does not match the file name | make them match |
| `tier_conflict:X` | add-on: the Enclave already has tier X | pick another name |
| `duplicate_guid:G` (add-on) | the Enclave or an earlier add-on claims G | remove it |
| `duplicate_session session=S with=A,B` | two mods claim session S | only one can have it |
| `duplicate_guid guid=G with=M` | mod M already claims G | use your own GUIDs |

Warnings read `enclave_warn mod=<id> <token>`. The file is still accepted. For add-ons, the line names the Enclave's mod.

| Warning | Meaning | Fix |
|---|---|---|
| `unknown_field:X` | field X is not known and was ignored | check the spelling |
| `unknown_field:population.X` | unknown field in a population row | remove it |
| `unknown_network_item:X` | X is not one of the nine network names (`paved_road` is a 1.0.2 name) | use `dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road` or `enbesa_quay` |
| `unknown_field:network_style` | `network_style` was dropped (one street set on Mod1) | remove `network_style` |

If there is no `enclave_ok` and no `enclave_skip` for your file, SBR did not see it. Check the folder and file name, that the mod is loaded, and that SBR is loaded. A line saying `enclave_scan_skip reason=no_mod_loader_log` means SBR could not list your mods.

## Logs and state files

They are in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written. All names start with `SBR2_`.

| File | What it is |
|---|---|
| `SBR2_log.txt` | main log, including `enclave_ok` and `enclave_skip` |
| `SBR2_state_earned_<participant>_<save>.txt` | earned items remembered per Enclave for this save |

## Checklist before release

- [ ] Every GUID is your own (1,000,000,000 or higher). No placeholders are left.
- [ ] Every GUID exists in your mod's assets, has the right template, is not base-game, and no good is in a menu list (SBR cannot check this itself).
- [ ] `SBR2_log.txt` shows `enclave_ok` for your mod, with no `enclave_warn`.
- [ ] Every building, module and tab of your Enclave is in the file.
- [ ] Every tab is also in `start`, `entry` or `population`.
- [ ] Every `population` item has a trigger with the same count.
- [ ] No base-game goods, fertilities or population levels are listed; goods, goods lists, fertilities and population assets stay out of `start`, `population` and `keep_visible`.
- [ ] `network` uses only `dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road` and `enbesa_quay`.
- [ ] `network_style` is removed; the Region asset names `Street` 2001228002, `QuayGroundDecal` 100446 and `QuayInvisibleGroundDecal` 101008.
- [ ] SBR is bundled in your mod, and your `modinfo.json` depends on it.
- [ ] You tested in game: enter, leave, come back, save and reload.
