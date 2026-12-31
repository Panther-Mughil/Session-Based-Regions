# The Enclave file

This guide is for mod makers who have never used Session Based Regions (SBR). It describes SBR 1.0.3, which has been tested in creative mode only. The full list of SBR's numbers and names is in [SBR GUIDs](guids.md).

## What an Enclave is

An **Enclave** is a session (a separate map you travel to) that your mod adds. Since SBR 1.0.3 every Enclave lives on the game's unused region slot **Mod1**. It has its own buildings and its own build menu.

The game gives every session in a region the same build menu. SBR changes that:

- Inside your Enclave, its earned items are shown. Other Enclaves' items are locked, and relocked on every pass even when already locked, so a grey preview left visible by another Enclave's trigger does not stay in your menu.
- Outside every Enclave (a vanilla region or the world map) SBR writes nothing.
- When only one Enclave is installed, there is nothing to lock from another Enclave.
- SBR stores no progress file and no save ID of its own; its only state file is the short-lived `SBR2_rightclick.txt` holding the player's own right-click setting while the wheel is off inside an Enclave. On each pass it works out the Enclave's open items from its `start`, `entry` and `population` rows (using the save's highest-ever counts), the author's own FeatureUnlock flags for `flags` rows, and creative mode.
- In creative mode every item the Enclave lists is open.

SBR does not make your buildings or menu tabs. Your mod adds them to the Mod1 construction menu itself. The Enclave file tells SBR which of them belong to your Enclave. SBR also tags no base-game building, module, slot or animal: make your own Mod1 copy of anything you want.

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

`enclave_ok` means the file was accepted. `content` is the number of different GUIDs in your unlock lists, `flags` item lists and `tabs`. `enclave_skip` means the whole file was refused. `enclave_warn` means the file was accepted but part of it was ignored. `enclave_addon_ok` means an add-on section was accepted. See [Problems](#problems).

SBR scans once per game start and reads only mods that have an Enclave or add-on file; it reads `modinfo.json` only where such a file exists and never reads asset XML. If the scan fails or `mod-loader.log` is not found, SBR retries up to 5 tries and then writes one line `enclave_scan_skip reason=no_mod_loader_log ...`. The log folder is probed once per game start. SBR shows no message in game.

`enclave_ok` does not prove that your item GUIDs exist or are the right kind. SBR does not read asset XML at runtime, so check your GUIDs against your mod's assets yourself before release (see the checklist).

## How the file works

The file is plain JSON, read as data and never run. It cannot contain comments. It may be up to 262,144 bytes.

A **GUID** may be written as a number or as a string of digits. It must be **1,000,000,000 or higher** (the base-game GUIDs are all smaller). A GUID below 1,000,000,000 is refused with `base_game_guid`. In `tier_good` only, a shared submod good may keep an older number, such as shared Rice (1440200); list it only when your mod or a shared submod defines it. GUIDs from 2001229800 to 2001229999 (SBR's own block) are reserved and refused.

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
| `flags` | list of objects | optional | empty |
| `protected` | list of GUIDs | optional | your `tabs` and `start` items |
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

Use your own population levels. A base-game GUID is refused (it is below 1,000,000,000). When two Enclaves use the same tier GUID, the later tier is refused and its population rows are dropped; the rest of its file stays.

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

- **Your mod must ship an unlock trigger for each item, and the game must register it.** SBR does not ask for or register triggers. The game registers a Trigger asset with `AutoRegisterTrigger` 1 (the vanilla default, unless the trigger sets it to 0). SBR does not run your trigger.
- SBR checks the count on each full pass: on every visit, and whenever the save's highest-ever count for that level changes. If you have ever had that many residents of that tier, the item opens.
- An item with no trigger does not open at the moment you reach the count. It waits for SBR's check on a later pass.
- **The count in the file and the count in your trigger must be equal.** SBR cannot read triggers at runtime, so check both by hand before release.

### `tier_good`

Items that SBR never unlocks in a normal game. The game or your mod opens them, for example goods that follow a population tier. SBR never locks an item listed in `tier_good`, so it stays as the game leaves it while you are inside any Enclave. Several Enclaves and add-ons may share the same `tier_good` GUID. A `tier_good` entry is refused if another Enclave lists that GUID as a lockable item (`tabs`, `start`, `entry`, `population`, `flags` or `own_trigger`); `keep_visible` and a tier GUID also count as claims. Only tier_good-to-tier_good sharing is free. A mod's own population tier may be listed in `tier_good` too; SBR ignores the repeat without a warning.

```json
"tier_good": [1999000040]
```

### `own_trigger`

Items that your own trigger unlocks. SBR treats these like `tier_good` and never unlocks them itself. SBR does not register or run your trigger. SBR cannot remember an `own_trigger` item while it is locked inside another Enclave. Use a `flags` row for an item your own FeatureUnlock flag opens; a GUID may be in only one list, so list such an item under `flags`, not under `own_trigger`. Every item left in `own_trigger` gets the warning `own_trigger_unremembered:<GUID>` in the log.

```json
"own_trigger": [1999000050]
```

### `flags`

Rows that connect your own FeatureUnlock flag to the items it opens. Each row has `flag` (a GUID) and `guids` (a list of GUIDs). When the flag is unlocked in the savegame, those items are open in this Enclave. The flag GUID and the item GUIDs are claimed by this Enclave; two Enclaves cannot share one flag. SBR reads the flag from the savegame and keeps no state file and no save ID of its own. The flag asset must be in your mod and its GUID at least 1,000,000,000.

```json
"flags": [
  { "flag": 1999000002, "guids": [1999000050, 1999000051] }
]
```

### `protected`

GUIDs an add-on may not remove. Without this list, your `tabs` and `start` items are protected. Population levels and other items are not automatic; list them here if you want them protected.

```json
"protected": [1999000001, 1999000020, 1999000021]
```

### When does an item open?

| List | Normal game | Who unlocks it |
|---|---|---|
| `start` | when you visit | SBR |
| `entry` | when you visit | SBR |
| `population` | when the count is reached | your trigger, plus SBR's check |
| `tier_good` | when the game or your mod unlocks it | not SBR |
| `own_trigger` | when your trigger fires | not SBR |
| `flags` | while your FeatureUnlock flag is open in the savegame | SBR (reads the flag) |

In creative mode SBR opens everything in every list.

Each item may be in only **one** of these lists, or in `keep_visible`.

### `network`

The nine shared Mod1 Network items owned by SBR. See [The network part](#the-network-part). The three quay streets (Enclave Quay Street 2001229804, Enclave Desert Quay Street 2001229812 and Enclave Snow Quay Street 2001229808, for a road on water) are not Network items and cannot be listed here.

```json
"network": { "dirt_road": "start", "brick_road": "start", "quay": { "tier": "settler", "count": 100 }, "snow_road": "never" }
```

### `keep_visible`

A field kept from 1.0.2 for existing files; SBR 1.0.3 accepts it and does not use it. You cannot list base-game menu items or tabs. A GUID here is claimed like any other entry, so it cannot also be in another list in the file. You also cannot keep another Enclave's item this way, because two Enclaves cannot claim the same GUID.

```json
"keep_visible": [1999000060]
```

## What SBR changes in the build menu

SBR locks the items of the **other** Enclaves while you are inside one Enclave, and unlocks that Enclave's earned items. It relocks another Enclave's lockable items on every session change and full pass, even when already locked, so a grey preview left visible by another Enclave's trigger is hidden again; base-game items, `tier_good` items, the current Enclave's own items and shared Network items are not touched. It does not hide a host region's menu and does not touch vanilla items. A building of yours that is in the Mod1 menu but not in your file is never locked or unlocked by SBR.

SBR adds no `;Mod1` tag to any base-game building, module, slot or animal (apart from its own four animal copies). Make your own Mod1 copy of anything you want.

SBR's scripts do not change the ornament menu or ornament mode. SBR empties the ready-made quick bar buttons in the base regions and Mod1 (all eight slots stay, empty); no script touches pins and the road hotkeys stay.

## Tooltips naming your Enclave

SBR adds one row to the four build-menu tooltips (10000117, 10000118, 25000020 and 25000125): **Constructable only in Enclaves**, with the Globe Icon (501342), shown for a building allowed in Mod1. You do not add this row. It uses Enclave Constructable Only Text (2001229854) and the condition `[StaticData Building AllowedInRegion(5, [RefGuid])]`.

The "The Required Good can be Produced in:" tooltip (25000205) names each production region by hand, so your Enclave does not appear there by itself. To show your own name and icon for your Enclave, add the infotip file to your mod:

```
YourMod/
  modinfo.json
  data/infotips/export.bin.xml
  data/infotips/infotips_region.include.xml
```

`export.bin.xml` holds only the Include:

```xml
<ModOps>
  <Include File="infotips_region.include.xml" />
</ModOps>
```

`infotips_region.include.xml` holds one ModOp. Replace 1999000001 with your session asset's GUID (it has your name in all 11 languages and your icon; if the text number does not resolve, use your Region asset's own text GUID instead) and replace 1999000100 and 1999000101 with the GUIDs of the goods your Enclave makes. The row shows when `[RefGuid]` equals one of those goods, joined with OR. A new good made in your Enclave must be added to this list.

The region card condition that vanilla uses (`[ToolOneHelper IsProductInProductionRegionList([RefGuid], <region card GUID>)]`) does not work when several Enclaves are installed. A product names only the region slot (`ProductionRegions/Item/RegionType` Mod1), and the game turns the slot into one card, the first one, so every Enclave's card shows the same first name. Listing your goods instead tells each Enclave's row apart.

```xml
<ModOps>
  <ModOp Type="addNextSibling" Path="//InfoElement[VisibilityElement/VisibilityElement/Condition = '[ToolOneHelper IsProductInProductionRegionList([RefGuid], 114327)]']">
    <InfoElement>
      <ElementType>4</ElementType>
      <ChildCount>2</ChildCount>
      <VisibilityElement>
        <ElementType>
          <ElementType>2</ElementType>
        </ElementType>
        <ChildCount>1</ChildCount>
        <VisibilityElement>
          <ElementType>
            <ElementType>2</ElementType>
          </ElementType>
          <ChildCount>2</ChildCount>
          <VisibilityElement>
            <ElementType>
              <ElementType>1</ElementType>
            </ElementType>
            <CompareOperator />
            <ResultType>
              <ResultType>1</ResultType>
            </ResultType>
            <ExpectedValueInt>1999000100</ExpectedValueInt>
            <Condition>[RefGuid]</Condition>
          </VisibilityElement>
          <VisibilityElement>
            <ElementType>
              <ElementType>1</ElementType>
            </ElementType>
            <CompareOperator />
            <ResultType>
              <ResultType>1</ResultType>
            </ResultType>
            <ExpectedValueInt>1999000101</ExpectedValueInt>
            <Condition>[RefGuid]</Condition>
          </VisibilityElement>
          <OperatorType>
            <OperatorType>1</OperatorType>
          </OperatorType>
        </VisibilityElement>
        <OperatorType />
      </VisibilityElement>
      <InfoElement>
        <ElementType>5</ElementType>
        <VisibilityElement>
          <ElementType>
            <ElementType>2</ElementType>
          </ElementType>
          <ChildCount>1</ChildCount>
          <VisibilityElement>
            <ElementType>
              <ElementType>1</ElementType>
            </ElementType>
            <CompareOperator />
            <ResultType />
            <ExpectedValueBool>False</ExpectedValueBool>
            <Condition>[ProductAssetData([RefGuid]) CanBeProducedInCurrentRegion]</Condition>
          </VisibilityElement>
          <OperatorType />
        </VisibilityElement>
        <Text>
          <TextGUID>11477</TextGUID>
          <Style />
        </Text>
        <BackgroundType />
      </InfoElement>
      <InfoElement>
        <ElementType>4</ElementType>
        <VisibilityElement>
          <ElementType>
            <ElementType>2</ElementType>
          </ElementType>
          <ChildCount>1</ChildCount>
          <VisibilityElement>
            <ElementType>
              <ElementType>1</ElementType>
            </ElementType>
            <CompareOperator>
              <CompareOperator>5</CompareOperator>
            </CompareOperator>
            <ResultType>
              <ResultType>1</ResultType>
            </ResultType>
            <Condition>[ToolOneHelper GetProductInProductionRegionListDLC([RefGuid], regionGUID)]</Condition>
          </VisibilityElement>
          <OperatorType />
        </VisibilityElement>
        <Icon>
          <Style />
        </Icon>
        <Text>
          <Text>DLC dependency if applicable  </Text>
          <Style />
        </Text>
        <Value>
          <Style />
        </Value>
        <WarningType />
        <BackgroundType />
      </InfoElement>
      <Icon>
        <IconGUID>1999000001</IconGUID>
        <Style />
      </Icon>
      <Text>
        <TextGUID>1999000001</TextGUID>
        <Style />
      </Text>
      <Value>
        <Style />
      </Value>
      <WarningType />
      <BackgroundType />
    </InfoElement>
  </ModOp>
</ModOps>
```

The example is the vanilla row for Enbesa (114327) copied for your Enclave, with the goods condition list and your session's name and icon on the row. `ChildCount` on the inner `VisibilityElement` must equal the number of goods listed, and `OperatorType` 1 on it joins them with OR.

## The network part

SBR owns nine shared Network items on Mod1, copied from the vanilla streets. Your file sets when each one opens inside your Enclave. SBR also owns the three quay streets, Enclave Quay Street (2001229804), Enclave Desert Quay Street (2001229812) and Enclave Snow Quay Street (2001229808), which a road becomes when it is laid on water; they are never in a tab, the quick bar or your Enclave file.

It has nine names, each `"start"`, `"never"` or `{ "tier": "...", "count": N }` with a tier from your `tiers`.

| Name | Shared item | Default if left out |
|---|---|---|
| `dirt_road` | Enclave Dirt Road (2001229801), ID 103 | `"start"` |
| `brick_road` | Enclave Paved Street (2001229802), ID 104 | `"start"` |
| `snow_road` | Enclave Snow Road (2001229807), ID 108 | `"never"` |
| `quay` | Enclave Quay (2001229803), ID 105 | `"never"` |
| `railway` | Enclave Railway (2001229805), ID 106 | `"never"` |
| `canal` | Enclave Canal (2001229806), ID 107 | `"never"` |
| `enbesa_dirt_road` | Enclave Desert Road (2001229809), ID 110 | `"never"` |
| `enbesa_brick_road` | Enclave Desert Paved Street (2001229810), ID 111 | `"never"` |
| `enbesa_quay` | Enclave Desert Quay (2001229811), ID 112 | `"never"` |

1.0.2's `paved_road` is replaced by `brick_road`. A `paved_road` entry in a format-2 file gives the warning `unknown_network_item:paved_road` and is ignored. Any other name outside the nine gives the same warning. The three Enbesa names default to `"never"`, also when missing. `network_style` is not a field; any value gives `unknown_field:network_style` and is ignored.

- With a tier and count, the item opens when the most residents of that tier you have ever had reaches the count.
- `"never"` keeps it closed inside your Enclave (normal and creative mode).
- Creative mode opens every Network item that is not `"never"`.
- The linked parts (the game's own quay bases, crossings and bridges, tagged `;Mod1`) are not menu items and have no level of their own.
- Only one crossing per road type may be valid in a region and only one rail street may be valid on Mod1: Enclave Railway (2001229805) is that rail street. The Enclave's Region asset must name `<Street>2001229801</Street>`, `<QuayGroundDecal>100446</QuayGroundDecal>` and `<QuayInvisibleGroundDecal>101008</QuayInvisibleGroundDecal>`. Its `CoastGUIDReplacements` sends each road to the quay street of its own set (Enclave Dirt Road 2001229801 and Enclave Paved Street 2001229802 to Enclave Quay Street 2001229804; Enclave Snow Road 2001229807 to Enclave Snow Quay Street 2001229808; Enclave Desert Road 2001229809 and Enclave Desert Paved Street 2001229810 to Enclave Desert Quay Street 2001229812) and keeps the rail rows (1010165/1010183 to 80138); a road must never point at the plain Enclave Quay (2001229803). Ground decals must use the Old World pieces, not a removed copy.

## What SBR never locks

SBR does not read asset XML at runtime, so it cannot see an asset's template. The rule is by field: **an item listed in `tier_good` is never locked**. Keep goods (`Product`), goods lists (`ProductList`, `ProductStorageList`), fertilities and population assets (`PopulationGroup`, `PopulationLevel`) out of `start`, `population`, `flags` and `keep_visible`, because SBR will lock them while you are in another Enclave.

Legacy `entry` lists that still name these kinds are treated like any other entry item, so SBR will lock them while you are in another Enclave. Move them to `tier_good` or out of the file before release.

## Your own slots and the Region's `SlotBuildings`

A mine, clay, oil, gas or river slot is an ordinary asset that needs only a GUID. Each Enclave brings its own copy, copied from the base-game slot and tagged `Mod1`. There is no shared slot asset, including the base-game Clay Deposit (101061). Your Region asset's `SlotBuildings` names the building that goes on each slot type, for example `Clay` to your own clay pit building. SBR tags no base-game slot.

**How spots work.** The map holds a marker, not a deposit: mining (1000029), clay (100417), oil (100849) and, for cold Enclaves, Arctic gas (113750) and Arctic mining (116037). The map's own mapping, or the game, swaps the marker for a deposit from the Enclave's own slot list. SBR sets the Mod1 slot counts per island on the map generator, halfway between the Old World and New World values. Your Enclave brings its own deposit assets for the markers on its map.

## Animals on your own map

SBR owns four Mod1-only animal sets copied from the base game: seagull, small fish, blue whale and orca. They are tagged `Mod1` only and show in every Enclave. Do not add your own animals to the shared Mod1 animal list, because the list shows in every Enclave. Place other animals on your own map instead. **Placing animals on your own map is not proven yet** and needs a game test.

## Fire, riot and illness chance

SBR keeps the shared base for fire, riot, illness, explosion and arctic illness, with its own Mod1 incident flags (Enclave Fire Incidents 2001229850, Enclave Riot Incidents 2001229851, Enclave Illness Incidents 2001229852 and Enclave Explosion Incidents 2001229853) and an empty incident start row on GeneralIncidentConfiguration (2001023) for Fire, Riot, Illness and Explosion. SBR also owns the Mod1 workforce value row on GoodValueBalancing (142977) and the Mod1 commuter pier row on ObjectmenuCommuterHarbourScene (501065), both with empty lists. **Each Enclave adds its own workers, workforce values and an incident population and count for each incident it wants. Without an incident entry for your people, the behaviour is not tested.**

Per-building risk is set on your own buildings, not in the Enclave file: `IncidentInfectable/IncidentInfectionChanceFactors` on the building asset (for example `BaseChance`, `DensityFactor` and `DensityDistance`, plus the other factors the template accepts).

Add your own workers to the Mod1 commuter pier list:

```xml
<ModOp Type="add" GUID="501065"
    Condition="!~/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList/Item[Workforce='1999000001']"
    Path="/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList">
    <Item>
        <Workforce>1999000001</Workforce>
    </Item>
</ModOp>
```

Add your own workforce value:

```xml
<ModOp Type="add" GUID="142977"
    Condition="!~/Values/GoodValueBalancing/WorkforceData/Mod1/Tiers/Item[WorkforceGUID='1999000001']"
    Path="/Values/GoodValueBalancing/WorkforceData/Mod1/Tiers">
    <Item>
        <WorkforceValue>1.262857</WorkforceValue>
        <WorkforceGUID>1999000001</WorkforceGUID>
    </Item>
</ModOp>
```

Add a population and count for each incident you want. Put the row under `Fire`, `Riot`, `Illness` or `Explosion`; the vanilla counts are Fire 200, Riot 250, Illness 1 and Explosion 200:

```xml
<ModOp Type="add" GUID="2001023"
    Condition="!~/Values/GeneralIncidentConfiguration/PerRegionUnlocks/Mod1/IncidentUnlocks/Fire/AreaPopulationUnlocks/Item[Population='1999000001']"
    Path="/Values/GeneralIncidentConfiguration/PerRegionUnlocks/Mod1/IncidentUnlocks/Fire/AreaPopulationUnlocks">
    <Item>
        <Population>1999000001</Population>
        <Amount>200</Amount>
    </Item>
</ModOp>
```

Repeat the last example for Riot, Illness and Explosion with your own population GUID and count. Without an incident entry for your people, the behaviour is not tested.

## Attractiveness and `CitySizes`

SBR sets `AttractivenessConfig` on HappinessBalancing (141576) for `Mod1` with `FeatureEnabled` 1 and an empty `CitySizes` list. Each Enclave adds its own `CitySizes` rows for its own population levels. Two Enclaves adding rows should not clash, but that has not been tested in game.

## Goods lists

SBR's goods menu is seven assets: the filter Enclave Product Filter (2001229840) and six main lists 2001229841 to 2001229846. SBR's lists are its own, built region by region: New World, Old World, Arctic and Enbesa entries sit directly in each list, and other region mods' lists are added only when that region mod is installed. Enclave Product List (Construction Materials) uses the shared Construction Materials list (501957) for the Old World, New World and Arctic, and Enbesa's own (502168). Vanilla and other mods' lists are never edited. An Enclave makes the product lists for its own people and its own goods, then puts its goods at the **top** of SBR's six main lists, as each base-game region shows its own goods first: use `Type="addPrevSibling"` before the first New World entry.

## Shared Mod1 settings

SBR's own Mod1 rows use the game's shapes. These notes show how an Enclave adds its own content.

### Garden bonuses

The five botanical garden sets point at SBR's own GuildhouseBuff copies (2001229860 to 2001229864): Enclave Amazonas Garden Bonus, Enclave Near East Garden Bonus, Enclave Subalpine Garden Bonus, Enclave Andean Garden Bonus and Enclave Enchanted Garden Bonus. Each keeps the game's name and +25% productivity, with an empty `EffectTargets` list and no `AddedFertility`. The Enclave needs its own botanical garden building. Add your farms to the bonus's `EffectTargets`:

```xml
<ModOp Type="add" GUID="2001229860"
    Condition="!~/Values/ItemEffect/EffectTargets/Item[GUID='1999000100']"
    Path="/Values/ItemEffect/EffectTargets">
    <Item>
        <GUID>1999000100</GUID>
    </Item>
</ModOp>
```

### Tourist specialists

The Mod1 tourist city levels use sixteen SBR pools (2001229875 to 2001229890), which point at five SBR reward lists: Enclave Visiting Specialists Common (2001229870), Uncommon (2001229871), Rare (2001229872), Epic (2001229873) and Legendary (2001229874). Add your own specialist to the lists it can appear in:

```xml
<ModOp Type="add" GUID="2001229870"
    Condition="!~/Values/RewardPool/ItemsPool/Item[ItemLink='1999000200']"
    Path="/Values/RewardPool/ItemsPool">
    <Item>
        <ItemLink>1999000200</ItemLink>
    </Item>
</ModOp>
```

Use the same shape on lists 2001229871 to 2001229874. The vanilla Old and New World pools are not changed.

### Festivals

Mod1 allows four festivals: `ArtsFestival;Commemoration;Carnival;AnarchyFest`. Beer Festival and Harvest Festival are left out. All Enclaves share this one list; SBR's row on FestivalConfig (141893) sets it.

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
  "flags": [
    { "flag": 1999000002, "guids": [1999000050] }
  ],
  "protected": [1999000001, 1999000020],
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
- SBR leaves 1999000040 to the game and your triggers. Item 1999000050 opens while your FeatureUnlock flag 1999000002 is open in the savegame.
- `protected` keeps the population level 1999000001 and start item 1999000020 from being removed by an add-on.
- Enclave Dirt Road opens from the start. Enclave Paved Street opens with the first trader. Enclave Quay opens at 100 settlers. `railway` stays closed; `canal` and `snow_road` are left out, so they stay closed too.

## Add-on files

Another mod can add, change and remove items of your Enclave. The add-on's author needs no permission from the Enclave's author.

An add-on mod ships one of two forms:

- **New form:** `data/sbr/addons.json`, one file with `"enclaves": { "<enclave_mod_id>": { ... } }`. Each section names one Enclave mod.
- **Old form:** `data/sbr/addons/<enclave_mod_id>.json`, one file per Enclave. The file can be a section with `add`, `change` and `remove`, or the older flat form where `tiers`, `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible` and `flags` are read as `add`. SBR cannot list folders, so the name must be exact.

| Field | Rule |
|---|---|
| `sbr_enclave_format` | required `2` at the root; a section inherits the root when omitted |
| `mod_id` | optional, the add-on's own `ModID` |
| `adds_to` | optional; must match the target Enclave's `ModID` / section name |
| `add` | optional object with the Enclave fields: `tiers`, `tabs`, `start`, `entry`, `population`, `tier_good`, `own_trigger`, `keep_visible`, `flags` |
| `change` | optional list of `{ "guid": GUID, "rule": "start" }`, `{ "guid": GUID, "rule": { "tier": "name", "count": N } }` or `{ "guid": GUID, "rule": { "flag": GUID } }` |
| `remove` | optional list of GUIDs, hidden while the add-on is installed |
| `about`, `mod_name` | ignored |

Rules:

- Every GUID must be defined in the add-on mod's own assets, written as a full `<Asset>`. SBR reads no XML at runtime, so check this yourself.
- An add-on file has no `name`, `session`, `host` or `network`; those fields are ignored with an `unknown_field` warning.
- `change` moves an item that is already in the Enclave (or was added by an earlier add-on) to the new rule. `remove` hides an item while the add-on is installed; uninstalling the add-on brings it back. SBR never deletes an asset.
- `add.tabs` may also list the same GUID in an unlock list, as in an Enclave file. `add.tier_good` may share a GUID with other `tier_good` entries, including the target's or another Enclave's, but a `tier_good` entry is refused if the GUID is a lockable claim of the target or another Enclave or add-on.
- A `population` row may use a tier declared in the add-on's own `add.tiers` or a tier of the target Enclave.
- A tier name the Enclave already uses is refused (`tier_conflict`). A GUID the Enclave or another add-on already claims is refused for that entry (`duplicate_guid`, `other_enclave_item`, `other_addon_item`); the rest of the section still loads. An add-on may not claim another Enclave's own item for a different Enclave.
- One add-on item may be listed for several Enclaves: the same add-on may add the same GUID to more than one target section. It opens in each Enclave when that Enclave's rule is met and is locked while you are inside an Enclave that does not open it.
- Two add-ons that change one item: add-ons are read in `ModID` order, the first wins, and the other entry is refused and logged with `already_changed_by:<mod_id>`.
- Removal respects the Enclave's `protected` list, or its `tabs` and `start` items when the list is missing. A protected removal is refused (`protected`).
- A section for an Enclave that is not installed is ignored without an error. A bad section or entry is refused and logged; it never stops the other sections, entries or add-on files. An Enclave mod itself cannot have an add-on for its own Enclave.
- Log lines: `enclave_addon_ok addon=<id> adds_to=<target> path=...`, `enclave_warn addon=<id> adds_to=<target> entry_refused:<reason>:<section>:<value>` and `enclave_warn addon=<id> adds_to=<target> section_refused:<reason> path=...`.

<!-- example: addon -->
```json
{
  "sbr_enclave_format": 2,
  "mod_id": "your_addon_id",
  "enclaves": {
    "your_mod_id": {
      "sbr_enclave_format": 2,
      "add": {
        "start": [1999500010],
        "population": [
          { "tier": "settler", "count": 100, "guids": [1999500012] }
        ]
      },
      "change": [
        { "guid": 1999500013, "rule": { "flag": 1999500001 } }
      ],
      "remove": [1999500014]
    }
  }
}
```

The old form uses the same section at `data/sbr/addons/your_mod_id.json`, either with `add`, `change` and `remove`, or with the old flat lists at the top level.

## Rules and limits

- **GUID range:** 1,000,000,000 or higher (7 to 10 digits). A GUID below 1,000,000,000 is refused with `base_game_guid`; the one exception is a shared submod good in `tier_good`. Any other badly formed GUID is `bad_guid`.
- **Reserved ranges:** 2001229800 to 2001229999 are refused.
- **Base game and typos:** the runtime only checks the number. SBR does not read asset XML, so check yourself that every GUID is defined in your mod, has the right template, and is not a good in a menu list. See [What SBR never locks](#what-sbr-never-locks).
- **Duplicates in one file:** a GUID can be in one unlock list, `flags` row or `keep_visible`, once; within `tiers` each GUID can appear once; `protected` does not count as a claim. `tabs` is counted separately. A repeated GUID refuses the whole file with `duplicate_guid:G`. Across files, `tier_good` entries may share a GUID with each other; a `tier_good` entry is refused when another Enclave claims that GUID outside `tier_good`.
- **Two mods on one session:** the mod whose `ModID` sorts first keeps the session; the other file is refused and logged (`duplicate_session session=... with=<winner>`).
- **Two mods claiming one GUID:** the mod whose `ModID` sorts first keeps the GUID; the other entry is refused and logged (`entry_refused:duplicate_guid:...`), and the rest of its file still loads. A refused tier also drops that tier's population rows, and its network rules stay closed.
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
| `bad_flags` | `flags` is not a list | use `[ ]` |
| `bad_flags_row` | a flags row is not an object, or its `guids` is not a list | fix the row |
| `bad_protected` | `protected` is not a list | use `[ ]` |
| `bad_population` | `population` is not a list | use `[ ]` |
| `bad_population_row` | a row is not an object, or `guids` is not a list | fix the row |
| `unknown_tier:X` | a row or `network` names a tier not in `tiers` | add it to `tiers` |
| `bad_count` | a count is not a whole number above 0 | fix the count |
| `bad_network` | `network` is not an object | use `{ }` |
| `bad_network:NAME` | a rule is not `"start"`, `"never"` or a tier and count | fix the rule |
| `bad_adds_to` | add-on: `adds_to` is badly formed | use the Enclave's `ModID` |
| `addon_orphan:X` | add-on: `adds_to` does not match the target Enclave | make them match |
| `bad_add` | add-on section: `add` is not an object | use `{ }` |
| `bad_change`, `bad_change_row` | add-on: `change` is not a list, or a row is not an object | fix the list or row |
| `bad_remove` | add-on: `remove` is not a list | use `[ ]` |
| `tier_conflict:X` | add-on: the Enclave already has tier X | pick another name |
| `duplicate_guid:G` (add-on) | the Enclave or an earlier add-on claims G | remove it |
| `duplicate_session session=S with=A` | two mods claim session S | only one can have it; the first by `ModID` stays |
| `duplicate_guid guid=G with=M` | mod M already claims G | use your own GUIDs |
| `entry_refused:...` | one add-on or Enclave entry was refused (`base_game_guid`, `bad_guid`, `duplicate_guid`, `protected`, `item_not_in_enclave`, `other_enclave_item`, `other_addon_item`, `already_changed_by`, `unknown_tier`, `bad_count`, `bad_change_rule`, `bad_tier_name`) | fix that entry; the rest of the section or file still loads |
| `section_refused:<reason>` | add-on: one section in `addons.json` is not an object or has a bad format, `mod_id`, `adds_to` or `add` | fix that section; other sections still load |

Warnings read `enclave_warn mod=<id> <token>` for an Enclave file or `enclave_warn addon=<id> adds_to=<target> ...` for an add-on. The section or file is still accepted. The `entry_refused` and `section_refused` lines count refused entries; refused entries do not stop the rest.

| Warning | Meaning | Fix |
|---|---|---|
| `unknown_field:X` | field X is not known and was ignored | check the spelling |
| `unknown_field:population.X` | unknown field in a population row | remove it |
| `unknown_field:flags.X` | unknown field in a flags row | remove it |
| `unknown_field:add.X` | unknown field inside an add-on `add` object | remove it |
| `own_trigger_unremembered:G` | own_trigger item G is not covered by a flags row, so SBR cannot remember it | list it under `flags` with your FeatureUnlock flag, or accept the warning |
| `unknown_network_item:X` | X is not one of the nine network names (`paved_road` is a 1.0.2 name) | use `dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road` or `enbesa_quay` |
| `unknown_field:network_style` | `network_style` was dropped (one street set on Mod1) | remove `network_style` |

If there is no `enclave_ok`, `enclave_skip`, `enclave_addon_ok` or `section_refused` for your file, SBR did not see it. Check the folder and file name, that the mod is loaded, and that SBR is loaded. A line saying `enclave_scan_skip reason=no_mod_loader_log` means SBR could not list your mods after 5 tries.

## Logs and state files

SBR writes one log file, `SBR2_log.txt`, in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written. Its only state file is the short-lived `SBR2_rightclick.txt` (the player's own right-click setting while the wheel is off inside an Enclave, removed after the restore holds for 5 s). There is no earned-item file in SBR 1.0.3. The only other file SBR creates is a short-lived `SBR2_probe.tmp` to test whether the log folder can be written, and it removes it at once. Flag progress lives in the savegame through the author's own FeatureUnlock flags.

## Checklist before release

- [ ] Every GUID is your own (1,000,000,000 or higher). No placeholders are left.
- [ ] Every GUID exists in your mod's assets, has the right template, is not base-game, and no good is in a menu list (SBR cannot check this itself).
- [ ] Every slot, building, animal and goods list your Enclave needs is your own Mod1 copy; the Region's `SlotBuildings` names your own slot buildings.
- [ ] `SBR2_log.txt` shows `enclave_ok` for your mod and `enclave_addon_ok` for each accepted add-on, with no `enclave_warn`.
- [ ] Every building, module and tab of your Enclave is in the file.
- [ ] Every tab is also in `start`, `entry` or `population`.
- [ ] Every `population` item has a trigger with exactly the same count as the file.
- [ ] Every `flags` row names your own FeatureUnlock flag and its items; no `own_trigger` item is left without a `flags` row unless you accept the warning.
- [ ] No base-game goods, fertilities or population levels are listed; goods, goods lists, fertilities and population assets stay out of `start`, `population` and `keep_visible`.
- [ ] Your mod makes the lists for its own people and its own goods, then adds its goods to SBR's six main goods lists (2001229841 to 2001229846) at the top, using `Type="addPrevSibling"` before the first New World entry.
- [ ] If your people need attractiveness, your mod adds `CitySizes` rows to HappinessBalancing (141576) for its own population levels.
- [ ] Your mod adds its own workers, workforce values and incident population rows; without an incident entry the behaviour is not tested.
- [ ] If your buildings need fire, riot or illness chance, `IncidentInfectable/IncidentInfectionChanceFactors` is set on your own building assets.
- [ ] `network` uses only `dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road` and `enbesa_quay`.
- [ ] `network_style` is removed; the Region asset names `Street` 2001229801, `QuayGroundDecal` 100446 and `QuayInvisibleGroundDecal` 101008.
- [ ] SBR is bundled in your mod, and your `modinfo.json` depends on it.
- [ ] You tested in game: enter, leave, come back, save and reload.
