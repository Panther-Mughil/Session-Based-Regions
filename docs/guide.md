# Guide

So you're making a new map for Anno 1800 and you want it to have its own build menu. SBR does that for you, and in this guide your map is called an Enclave. Keep in mind that it has only been tested in creative mode so far.

A GUID is the number that names one thing in the game. The GUIDs here that start with `1999` are made up, so swap in your own.

## Step 1: Put SBR in your mod

Unpack the SBR zip into your mod folder. It should then look like this:

```
YourMod/
  modinfo.json
  data/sbr/enclave.json
  [Shared] session_based_regions/
    modinfo.json
    data/
```

## Step 2: Add your file

Create `data/sbr/enclave.json`. This file tells SBR which things in the menu belong to you. It is plain JSON, so comments and trailing commas aren't allowed. SBR checks it strictly: one mistake refuses the whole file, and the log lists every mistake with its key and value.

A very small file can look like this, with one tab and two buildings that are open right away:

```json
{
  "sbr_enclave_format": 3,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "tabs": [1999000010],
  "open_at_start": [1999000010, 1999000020, 1999000021]
}
```

`session` is the GUID of your map's session. `mod_id` is the `ModID` in your `modinfo.json`. Notice that the tab appears twice: listing it in `tabs` marks it as yours, and listing it in an opening list opens it.

Most files also open things as the town grows or as your own switches are set:

```json
{
  "sbr_enclave_format": 3,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "population_levels": { "settler": 1999000001, "trader": 1999000002 },
  "tabs": [1999000010, 1999000011],
  "open_at_start": [1999000010, 1999000020, 1999000021],
  "open_at_population": [
    { "level": "settler", "count": 100, "items": [1999000030] },
    { "level": "trader", "count": 1, "items": [1999000011, 1999000031] }
  ],
  "never_lock": [1999000040, 1440200],
  "roads": {
    "dirt_road": "start",
    "brick_road": { "level": "settler", "count": 50 },
    "quay": { "level": "settler", "count": 100 }
  }
}
```

`population_levels` gives your population levels short names. Each `open_at_population` row then says how many of those people you need before certain things open. A count is the highest number of people ever reached in that level.

### Goods and `never_lock`

Put goods, goods lists and fertilities (what can grow on an island) in `never_lock`, which SBR never locks and never opens, even in creative mode. Use `never_lock` only for goods and similar things, never for buildings or tabs. All Enclaves share one menu, and a tab shows on every Enclave as long as one building in it is open. Any number of Enclaves can list the same thing in `never_lock`, and a shared good with a low number, like Rice (1440200), is fine there.

### Base-game population levels

`population_levels` also accepts the base game's own population levels. Use these numbers in `open_at_population`, `open_when_all` and `roads`. SBR does not lock, unlock or claim them, so any number of Enclaves can use the same one. These are the PopulationLevel7 assets in the base game:

| In-game name | Number |
|---|---|
| Farmers | 15000000 |
| Workers | 15000001 |
| Artisans | 15000002 |
| Engineers | 15000003 |
| Investors | 15000004 |
| Jornaleros | 15000005 |
| Obreros | 15000006 |
| Artista | 5403 |
| Explorers | 112642 |
| Technicians | 112643 |
| Shepherds | 114329 |
| Elders | 114330 |
| Scholars | 118745 |
| Tourists | 601379 |

The count is the highest number of people ever reached in that level. SBR cannot tell a wrong base-game number from a right one at run time, so copy the numbers from this table.

### Switches and `open_by_switch`

An `open_by_switch` row opens its items while the game reports the switch asset as unlocked. The switch can be a FeatureUnlock of your own (one Enclave claims it) or a base-game number (shared, never locked or opened by SBR). The same is true for a switch used inside `open_when_all`.

### `open_when_all`

An `open_when_all` row opens its items once every condition in its `needs` list is met. It needs at least 2 conditions, a mix of population levels and switches:

```json
"open_when_all": [
  { "needs": [ { "level": "settler", "count": 100 }, { "switch": 1999000003 } ], "items": [1999000060] }
]
```

### Things your own trigger opens

`open_by_trigger` lists things your own trigger unlocks. SBR leaves them alone inside your Enclave, but it locks them in other Enclaves and cannot open them again. So your trigger must repeat on that map, with a session condition and a reset. If it cannot, use `open_by_switch` instead.

SBR opens the `open_at_population` items by itself. That hasn't been tested in a normal game yet, so add your own unlock trigger with the same count as well.

[Settings](settings.md) explains every field.

## Step 3: Start the game

Start the game, load a save and travel to your map. The mod loader has been built into the game since Game Update 17.

## What your mod needs

SBR doesn't make a map for you, so you bring your own map and session. Every Enclave uses Mod1, a spare region slot in the game. That means your buildings need `<AssociatedRegions>Mod1</AssociatedRegions>` and your map template needs `<TemplateRegion>Mod1</TemplateRegion>`. You also need the two things below.

### A Region card

A Region card is the entry that describes your map's region to the game, and your session points to one of your own. Copy a complete one of the base game's, such as Region South America (5000001), give it your GUID and change the lines below. They connect SBR's roads and quays.

```xml
<Region>
  <RegionID>Mod1</RegionID>
  <Street>2001229801</Street>
  <QuayGroundDecal>100446</QuayGroundDecal>
  <QuayInvisibleGroundDecal>101008</QuayInvisibleGroundDecal>
  <CoastGUIDReplacements>
    <Item><OldGUID>2001229801</OldGUID><NewGUID>2001229804</NewGUID></Item>
    <Item><OldGUID>2001229802</OldGUID><NewGUID>2001229804</NewGUID></Item>
    <Item><OldGUID>2001229807</OldGUID><NewGUID>2001229808</NewGUID></Item>
    <Item><OldGUID>1010165</OldGUID><NewGUID>80138</NewGUID></Item>
    <Item><OldGUID>1010183</OldGUID><NewGUID>80138</NewGUID></Item>
  </CoastGUIDReplacements>
</Region>
```

### Menu tabs

Make your own tab and add it to the Mod1 menu. The menu has two views, so the tab goes into both.

```xml
<ModOps>
  <ModOp Type="addNextSibling" GUID="5466">
    <Asset>
      <Template>ConstructionCategory</Template>
      <Values>
        <Standard>
          <GUID>1999000010</GUID>
          <Name>My tab</Name>
          <IconFilename>data/ui/2kimages/main/icons/icon_session_southamerica.png</IconFilename>
        </Standard>
        <ConstructionCategory>
          <BuildingList>
            <Item><Building>1999000020</Building></Item>
            <Item><Building>1999000021</Building></Item>
          </BuildingList>
        </ConstructionCategory>
        <Text>
          <LocaText>
            <English><Text>My tab</Text></English>
          </LocaText>
        </Text>
        <Locked />
      </Values>
    </Asset>
  </ModOp>
  <ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/CategoryMode/Tier/Categories">
    <Item><Category>1999000010</Category></Item>
  </ModOp>
  <ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/CategoryMode/BuildingCategory/Categories">
    <Item><Category>1999000010</Category></Item>
  </ModOp>
</ModOps>
```

## Did it work?

Open `SBR2_log.txt`, which you'll find in the game's `logs` folder or in `Documents/Anno 1800/logs`. If all went well, you'll see lines like these:

```
2026-01-01 12:00:00 | sbr | enclave_ok mod=your_mod_id session=1999000000 name=Example Isle region=Mod1 content=3
2026-01-01 12:00:00 | sbr | enclave_scan loaded=1 accepted=1 skipped=0 addons=0
```

A refused file starts with one line `enclave_refused` that names the mod and the number of mistakes, followed by one `enclave_refused_reason` line per mistake. You won't see any message in the game, and SBR can't tell whether a GUID is wrong, so check your GUIDs yourself.

## Common mistakes

1. **The log doesn't mention your mod.** Check the path `data/sbr/enclave.json`, make sure the folder has a `modinfo.json`, and make sure your mod and SBR are both loaded.
2. `bad_json`: the file isn't valid JSON. The line number is in the log. Look for comments and trailing commas.
3. `old_format`: change the line to `"sbr_enclave_format": 3`.
4. `old_key`: a field has an older name; the line gives the new name.
5. `unknown_key`: remove the field or fix its spelling.
6. `base_game_guid`: that number is below 1,000,000,000. Only `never_lock`, base-game `population_levels` values and base-game switches may use those. All other GUIDs must be your own.
7. `duplicate_guid`: something is listed twice. Each item goes in one opening list. Tabs are the exception: a tab goes in `tabs` and in the list that opens it.
8. `unknown_level`: a row uses a name that you haven't put in `population_levels`.
9. `tab_not_opened`: add the tab to an opening list such as `open_at_start`.
10. `opens_nothing`: list at least one thing to open.
11. `mod_id_mismatch`: correct your `mod_id` or delete the line.
12. **There's no quay, railway, canal or snow road.** These stay closed until you open them in `roads`.
13. **A building shows up too early.** SBR doesn't lock your own items while they wait to be opened, so give the asset `<Locked />`.

## Publishing

When you release your mod, include the `[Shared] session_based_regions` folder as real files, not as a link. Then add SBR to both of these lists in your mod's `modinfo.json`:

```jsonc
"ModDependencies": ["session_based_regions"],
"LoadAfterIds": ["session_based_regions"]
```

Only the folder name has the brackets; the ID doesn't. If several mods include SBR, the loader uses the newest version.
