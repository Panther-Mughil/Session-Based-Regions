# The Enclave file

This guide is for mod makers who have never used Session Based Regions (SBR). It describes SBR 1.0.2, which is not tested in game yet.

## What an Enclave is

An **Enclave** is a session (a separate map you travel to) that your mod adds inside an existing region, such as the New World. It has its own buildings and its own build menu.

The game gives every session in a region the same build menu. SBR changes that:

- Inside your Enclave, the host region's build menu is hidden. Your items show instead.
- Outside it, your items are hidden and the host menu comes back.
- What you unlock inside and outside is remembered separately, for each save.
- The right-click menu is off inside an Enclave. Outside, you get your own setting back.

SBR does not make your buildings or menu tabs. Your mod adds them to the game's construction menu as usual. The Enclave file tells SBR which of them belong to your Enclave.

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
  "sbr_enclave_format": 1,
  "session": 1999000000,
  "name": "Example Isle",
  "host": "new_world",
  "tabs": [1999000010],
  "start": [1999000010, 1999000020, 1999000021]
}
```

It names your session, one menu tab and two buildings. All three items are open from your first visit.

### 3. Bundle SBR

Players do not install SBR on its own. Download `Session_Based_Regions_<version>.zip` from the Releases page. Unpack its contents into a folder called `session_based_regions` inside your mod. Add `session_based_regions` to `ModDependencies` and `LoadAfterIds` in your `modinfo.json`. If several mods carry SBR, the loader keeps the highest version.

### 4. Check that it was accepted

Start the game, load a save, and open `SBR.log`. It is in the game's `logs` folder. If SBR cannot write there, it uses `Documents/Anno 1800/logs`. Look for lines like these:

```
2026-01-01 12:00:00 | sbr | enclave_ok mod=your_mod_id session=1999000000 name=Example Isle region=Colony01 content=3
2026-01-01 12:00:00 | sbr | enclave_scan loaded=1 accepted=1 skipped=0 addons=0
```

`enclave_ok` means the file was accepted. `content` is the number of different GUIDs in your unlock lists and `tabs`. `enclave_skip` means the whole file was refused. `enclave_warn` means the file was accepted but part of it was ignored. See [Problems](#problems).

`enclave_ok` does not prove that your item GUIDs exist. SBR checks that the session exists, but not the items.

## How the file works

The file is plain JSON, read as data and never run. It cannot contain comments. It may be up to 262,144 bytes.

A **GUID** may be written as a number or as a string of digits. It needs 7 to 10 digits. GUIDs from 2001229960 to 2001229999 are reserved and refused.

## Fields

| Field | Type | Needed? | Default |
|---|---|---|---|
| `sbr_enclave_format` | number | required | none |
| `session` | GUID | required | none |
| `name` | string | required | none |
| `host` | string | optional | taken from the session asset |
| `mod_id` | string | optional | your mod's `ModID` |
| `tiers` | object | needed for counts | empty |
| `tabs` | list of GUIDs | optional | empty |
| `start` | list of GUIDs | optional | empty |
| `entry` | list of GUIDs | optional | empty |
| `population` | list of objects | optional | empty |
| `tier_good` | list of GUIDs | optional | empty |
| `own_trigger` | list of GUIDs | optional | empty |
| `network` | object | optional | paved road from the start, the rest closed |
| `keep_visible` | list of GUIDs | optional | empty |
| `about`, `mod_name`, `region` | any | optional | ignored |

Any other field is ignored, with an `unknown_field` warning.

### `sbr_enclave_format`

The version of the file format. Write `1`. A higher number is refused. SBR also accepts the names `format_version` and `format`.

```json
"sbr_enclave_format": 1
```

### `session`

The GUID of your session asset. SBR must find it in the `assets.xml` of a loaded mod, or in a file that `assets.xml` includes, written as a full `<Asset>`. Base-game sessions are refused. In game, this decides where your rules apply.

```json
"session": 1999000000
```

### `name`

A non-empty name. It is used in the log, cut to 40 characters there. It does not change any text in the game.

```json
"name": "Example Isle"
```

### `host`

The region your session belongs to. It decides which build menu is hidden and which network items exist.

| Value | Also accepted | Region |
|---|---|---|
| `old_world` | `Moderate` | Old World |
| `new_world` | `Colony01` | New World |
| `enbesa` | `Africa` | Enbesa |
| `arctic` | `Arctic` | Arctic |
| `new_horizons_asia` | `Mod2` | region added by the New Horizons mod |
| `return_to_the_orient` | `Mod3` | region added by the Return to the Orient mod |

If you leave it out, SBR reads the session asset's `<Region>` and looks up that region's `RegionID`. If that fails, the file is refused with `unknown_host`.

```json
"host": "new_world"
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

Use your own population levels. SBR accepts a base-game one here, but two Enclaves that use the same tier GUID clash.

### `tabs`

The GUIDs of your construction menu tabs. In game, they are hidden outside your Enclave.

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

Items opened on entering the Enclave. In 1.0.2 this works exactly like `start`. You may use the two names to sort your list.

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
- SBR also checks the count when you enter. If you have ever had that many residents of that tier, the item opens at once.
- An item with no trigger does not open at the moment you reach the count. It waits for SBR's check on a later visit.
- Use the same count in the file and in your trigger.

### `tier_good`

Items that SBR never unlocks in a normal game. The game or your mod opens them, for example goods that follow a population tier. SBR keeps them apart from your home region and gives them back when you return.

```json
"tier_good": [1999000040]
```

### `own_trigger`

Items that your own trigger unlocks. In 1.0.2 SBR treats these exactly like `tier_good`. SBR does not register or run your trigger.

```json
"own_trigger": [1999000050]
```

### When does an item open?

| List | Normal game | Who unlocks it |
|---|---|---|
| `start` | when you visit | SBR |
| `entry` | when you visit | SBR |
| `population` | when the count is reached | your trigger, plus SBR's check on entry |
| `tier_good` | when the game or your mod unlocks it | not SBR |
| `own_trigger` | when your trigger fires | not SBR |

In creative mode SBR opens everything in all five lists.

Each item may be in only **one** of these lists, or in `keep_visible`.

### `network`

The shared road, quay, railway and canal items of the host region. See [The network part](#the-network-part).

```json
"network": { "paved_road": "start", "quay": { "tier": "settler", "count": 100 } }
```

### `keep_visible`

Items that would be hidden inside your Enclave but should stay, for example a building from another mod. SBR leaves them alone there. You cannot list base-game menu items or tabs. A GUID here cannot also be in an unlock list. You also cannot keep another Enclave's item this way, because two Enclaves cannot claim the same GUID.

```json
"keep_visible": [1999000060]
```

## What is hidden inside your Enclave

SBR hides the items of the host region's build menu, and the items of other Enclaves in that region. It does not hide your listed items. A building of yours that is in the menu but not in the file counts as host content, so it is hidden inside your Enclave. List every one.

Ornament mode is not touched.

## The network part

Streets and quays are the game's own items. A copy would need one of only 256 internal street IDs, so do not clone them for your Enclave. Use `network` to say when the base-game ones open.

It has four names. Each takes `"start"`, `"never"`, or `{ "tier": "...", "count": N }` with a tier from your `tiers`.

| Name | Default if left out |
|---|---|
| `paved_road` | `"start"` |
| `quay` | `"never"` |
| `railway` | `"never"` |
| `canal` | `"never"` |

What each name means in each host:

| Name | Old World | New World | Enbesa |
|---|---|---|---|
| `paved_road` | Paved Street (1010035) | Paved Street (101309) | Paved Street (119029) |
| `quay` | Quay (1010567) | Quay (101339) | Quay (117729) |
| `railway` | Railway (1010136) | Railway (1010136) | Railway (119035), needs a DLC |
| `canal` | none | none | Canal (112842) |

The other hosts have no network items, so their `network` names only cause warnings.

- With a tier and count, the item opens when the most residents of that tier you have ever had reaches the count.
- `"never"` keeps it closed inside your Enclave.
- Creative mode opens everything that is not `"never"`.
- Dirt Road (1000178), Dirt Road (101308), Desert Road (114523) and the Arctic Road (112113) are always open. You cannot change them.

At home, these items follow the base game:

| Item | Opens at home with |
|---|---|
| Paved Street (1010035) | 1 Worker |
| Quay (1010567) | 150 Workers |
| Railway (1010136) | 1 Engineer or 600 Obreros |
| Paved Street (101309) | 1 Obrero |
| Quay (101339) | 100 Jornaleros |
| Paved Street (119029) | 1 Elder |
| Quay (117729) | 150 Shepherds |

The base game handles Enbesa's railway and canal itself.

In creative mode every item in this table is open at home.

**An early unlock does not carry home.** If your Enclave opens an item before the player has earned it at home, SBR locks it again on return.

## What SBR never locks

SBR does not lock or hide goods (`Product`), goods lists (`ProductList`, `ProductStorageList`), fertilities, or population assets (`PopulationGroup`, `PopulationLevel`). This is true even if you list them.

SBR recognises these only when a **mod** defines them, written with their own `<Template>`. **Do not list a base-game good, fertility or population level** in an unlock list. SBR may lock it in the player's home regions.

## A full example

<!-- example: full -->
```json
{
  "sbr_enclave_format": 1,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "host": "new_world",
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
    "paved_road": { "tier": "trader", "count": 1 },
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
- The paved street opens with the first trader and the quay at 100 settlers. The railway stays closed.
- Item 1999000060 is not hidden inside the Enclave.

## Add-on files

Another mod can add its own items to your Enclave.

The file goes in the add-on mod, at `data/sbr/addons/<enclave_mod_id>.json`. `<enclave_mod_id>` is the `ModID` of the Enclave mod. SBR cannot list folders, so the name must be exact. The Enclave mod itself cannot have an add-on for its own Enclave.

| Field | Rule |
|---|---|
| `sbr_enclave_format` | required, `1` |
| `mod_id` | optional, the add-on's own `ModID` |
| `adds_to` | optional, the Enclave mod's `ModID` |
| `tiers` | optional, new tier names only |
| `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible` | optional, as above |
| `about`, `mod_name` | ignored |

Rules:

- Every GUID must be defined in the add-on mod's own `assets.xml`, written as a full `<Asset>`.
- An add-on cannot change `name`, `session`, `host` or `network`.
- A tier name that the Enclave already uses is refused.
- A `population` row can only use a tier declared in the add-on file itself. So an add-on **cannot** tie a building to the Enclave's own tiers. Use `start`, or `own_trigger` with your own trigger.
- A GUID that the Enclave already claims is refused.
- A refused add-on does not affect the Enclave. Add-ons are read in order of their `ModID`. If two clash, the first one wins.
- An add-on for an Enclave that is not installed, or was refused, is not read and not logged.

<!-- example: addon -->
```json
{
  "sbr_enclave_format": 1,
  "mod_id": "your_addon_id",
  "adds_to": "your_mod_id",
  "start": [1999500010],
  "own_trigger": [1999500011]
}
```

## The older row form

SBR 1.0.2 also accepts a form with one row per GUID. Use the form above for new files. In the row form:

- Write `format_version`, not `sbr_enclave_format`, and none of `start`, `entry`, `population`, `tier_good` or `own_trigger` at the top. Otherwise SBR reads the file as the form above and refuses it, for example with `bad_guid:tabs`.
- `mod_id`, `name`, `session`, `host`, `tabs` and `menu` are required. `other`, `tiers`, `network`, `keep_visible` and `about` are optional.
- Each row is `{ "guid": ..., "unlock": ... }`. `unlock` is `"start"`, `"entry"`, `"tier_good"`, `"own_trigger"` or `{ "tier": "...", "count": N }`. A row may have a `name`. A row with `"own_trigger"` may have a `trigger` GUID, which SBR only checks for shape.

<!-- example: rows -->
```json
{
  "format_version": 1,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "host": "new_world",
  "tiers": { "settler": 1999000001 },
  "tabs": [ { "guid": 1999000010, "unlock": "start" } ],
  "menu": [
    { "guid": 1999000020, "unlock": "start" },
    { "guid": 1999000030, "unlock": { "tier": "settler", "count": 100 } }
  ]
}
```

## Rules and limits

- **GUID length:** 7 to 10 digits. A shorter base-game GUID is reported as `vanilla_claim`, any other short one as `bad_guid`.
- **Reserved range:** 2001229960 to 2001229999 is refused. Also avoid 2001229950 to 2001229959, which SBR uses for its tabs.
- **Base game:** base-game sessions, menu items and menu tabs are refused. This check does not cover every base-game asset. See [What SBR never locks](#what-sbr-never-locks).
- **Duplicates in one file:** a GUID can be in one unlock list or `keep_visible`, once. `tabs` is counted separately.
- **Two mods on one session:** both files are refused.
- **Two mods claiming one GUID** (tiers included): the mod whose `ModID` sorts first is kept, the other file is refused.
- **The same mod twice:** the highest version is read.

## Problems

The log line reads `enclave_skip path=... mod=... reason=<token>`. SBR stops at the first problem it finds in a file.

| Reason | Meaning | Fix |
|---|---|---|
| `too_large` | file over 262,144 bytes | make it smaller |
| `bad_json` | not valid JSON | remove comments and trailing commas |
| `not_object` | the file is not a JSON object | wrap it in `{ }` |
| `missing_field:format` | no format version | add `"sbr_enclave_format": 1` |
| `missing_field:mod_id`, `:name`, `:session`, `:host`, `:tabs`, `:menu` | a required field is missing | add it |
| `bad_format` | the version is not a whole number of 1 or more | write `1` |
| `unsupported_format:N` | newer than this SBR reads | write `1` |
| `mod_id_mismatch` or `mod_id_mismatch:expected=X` | `mod_id` is badly formed or is not the folder's `ModID` | copy `ModID`, or remove `mod_id` |
| `session_is_vanilla` | the session is a base-game one | use your own session |
| `session_not_found` | no loaded mod defines the session | check the GUID and that `assets.xml` includes it |
| `unknown_host` | `host` is unknown, or cannot be worked out | use a value from the `host` table |
| `vanilla_claim:G` | G is a base-game item, tab or session | remove it |
| `bad_guid:X` | a badly formed or reserved GUID in X (`session`, `tier:NAME`, a list name, or `trigger`) | use 7 to 10 digits outside the reserved range |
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
| `bad_section:X` | row form: `tabs`, `menu` or `other` is not a list | use `[ ]` |
| `bad_row:X` | row form: a row is not an object | fix the row |
| `bad_row:unlock:X` | row form: a row has no `unlock` | add it |
| `bad_row:trigger_without_own_trigger` | row form: `trigger` on the wrong kind of row | remove it |
| `bad_unlock:X`, `bad_unlock` | row form: unknown unlock rule | use an allowed rule |
| `bad_unlock_fields` | row form: extra field inside a count rule | keep only `tier` and `count` |
| `bad_adds_to` | add-on: `adds_to` is badly formed | use the Enclave's `ModID` |
| `addon_orphan:X` | add-on: `adds_to` does not match the file name | make them match |
| `not_own_guid:WHERE:G` | add-on: its mod does not define G | list only your own GUIDs |
| `tier_conflict:X` | add-on: the Enclave already has tier X | pick another name |
| `duplicate_guid:G` (add-on) | the Enclave or an earlier add-on claims G | remove it |
| `duplicate_session session=S with=A,B` | two mods claim session S | only one can have it |
| `duplicate_guid guid=G with=M` | mod M already claims G | use your own GUIDs |

Warnings read `enclave_warn mod=<id> <token>`. The file is still accepted. For add-ons, the line names the Enclave's mod.

| Warning | Meaning | Fix |
|---|---|---|
| `unknown_field:X` | field X is not known and was ignored | check the spelling |
| `unknown_field:population.X` | unknown field in a population row | remove it |
| `unknown_field:tabs.X`, `menu.X`, `other.X` | row form: unknown field in a row | remove it |
| `unknown_network_item:X` | the host has no network item X | check the name and the host |

If there is no `enclave_ok` and no `enclave_skip` for your file, SBR did not see it. Check the folder and file name, that the mod is loaded, and that SBR is loaded. A line saying `mod-loader.log not found` means SBR could not list your mods.

## Checklist before release

- [ ] Every GUID is your own. No placeholders are left.
- [ ] `SBR.log` shows `enclave_ok` for your mod, with no `enclave_warn`.
- [ ] Every building, module and tab of your Enclave is in the file.
- [ ] Every tab is also in `start`, `entry` or `population`.
- [ ] Every `population` item has a trigger with the same count.
- [ ] No base-game goods, fertilities or population levels are listed.
- [ ] SBR is bundled in your mod, and your `modinfo.json` depends on it.
- [ ] You tested in game: enter, leave, come back, save and reload.
