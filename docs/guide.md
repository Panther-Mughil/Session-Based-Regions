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

Create `data/sbr/enclave.json`. This file tells SBR which things in the menu belong to you. It is plain JSON, so comments and trailing commas aren't allowed.

A very small file can look like this, with one tab and two buildings that are open right away:

```json
{
  "sbr_enclave_format": 2,
  "session": 1999000000,
  "name": "Example Isle",
  "tabs": [1999000010],
  "start": [1999000010, 1999000020, 1999000021]
}
```

`session` is the GUID of your map's session. Notice that the tab appears twice: listing it in `tabs` marks it as yours, and listing it in `start` opens it.

Most files also open things as the town grows:

```json
{
  "sbr_enclave_format": 2,
  "session": 1999000000,
  "name": "Example Isle",
  "tiers": { "settler": 1999000001, "trader": 1999000002 },
  "tabs": [1999000010, 1999000011],
  "start": [1999000010, 1999000020, 1999000021],
  "population": [
    { "tier": "settler", "count": 100, "guids": [1999000030] },
    { "tier": "trader", "count": 1, "guids": [1999000011, 1999000031] }
  ],
  "tier_good": [1999000040],
  "network": {
    "dirt_road": "start",
    "brick_road": { "tier": "settler", "count": 50 },
    "quay": { "tier": "settler", "count": 100 }
  }
}
```

`tiers` gives your population levels short names. Each `population` row then says how many of those people you need before certain things open. Goods, goods lists and fertilities (what can grow on an island) go in `tier_good`, which SBR never locks. Don't repeat your population levels there: each GUID goes in one list.

SBR opens the `population` items by itself. That hasn't been tested in a normal game yet, so add your own unlock trigger with the same count as well.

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

A line with `enclave_skip` means SBR rejected your whole file. With `enclave_warn`, the file was read but part of it was ignored. You won't see any message in the game, and SBR can't tell whether a GUID is wrong, so check your GUIDs yourself.

## Common mistakes

1. **The log doesn't mention your mod.** Check the path `data/sbr/enclave.json`, make sure the folder has a `modinfo.json`, and make sure your mod and SBR are both loaded.
2. `bad_json`: the file isn't valid JSON. Look for comments and trailing commas.
3. `unsupported_format:1`: change the line to `"sbr_enclave_format": 2`.
4. `base_game_guid:...`: that number is below 1,000,000,000, so use one of your own.
5. `duplicate_guid:...`: something is listed twice. Each GUID goes in one list. Tabs are the exception: a tab goes in `tabs` and in the list that opens it.
6. `unknown_tier:...`: a row uses a name that you haven't put in `tiers`.
7. `mod_id_mismatch:expected=...`: correct your `mod_id` or delete the line.
8. **The log looks fine, but your tab is missing.** You've probably only listed it in `tabs`. Add it to `start` or `population` too.
9. **There's no quay, railway, canal or snow road.** These stay closed until you open them in `network`.
10. **A building shows up too early.** SBR doesn't lock your own items while they wait to be opened, so give the asset `<Locked />`.

## Publishing

When you release your mod, include the `[Shared] session_based_regions` folder as real files, not as a link. Then add SBR to both of these lists in your mod's `modinfo.json`:

```jsonc
"ModDependencies": ["session_based_regions"],
"LoadAfterIds": ["session_based_regions"]
```

Only the folder name has the brackets; the ID doesn't. If several mods include SBR, the loader uses the newest version.
