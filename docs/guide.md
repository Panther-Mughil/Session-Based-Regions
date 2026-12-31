# Guide

You're making a new map for Anno 1800 and you want it to have its own build menu. That's what SBR does. Your map is called an Enclave here.

This has only been tested in creative mode so far.

A GUID is the number that names one thing in the game. Every GUID here that starts with `1999` is made up. Put your own in.

## Step 1: Put SBR in your mod

Unpack the SBR zip into a folder inside your mod, like this:

```
YourMod/
  modinfo.json
  data/sbr/enclave.json
  [Shared] session_based_regions/
    modinfo.json
    data/
```

## Step 2: Add your file

The file is `data/sbr/enclave.json`. It tells SBR which things in the menu are yours. It can't have comments or trailing commas.

This is about as small as it gets. You get one tab and two buildings, open from the start:

```json
{
  "sbr_enclave_format": 2,
  "session": 1999000000,
  "name": "Example Isle",
  "tabs": [1999000010],
  "start": [1999000010, 1999000020, 1999000021]
}
```

`session` is the GUID of your map's session. Note that the tab is in `tabs` and in `start`. `tabs` says it's yours, `start` opens it.

A more normal file opens things as your town grows:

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

`tiers` gives short names to your population levels. A `population` row says "with this many of these people, open these". Put goods and the like in `tier_good`, so SBR never locks them.

SBR opens `population` items by itself. That isn't tested in a normal game yet, so also add your own unlock trigger with the same count.

[Settings](settings.md) has every field.

## Step 3: Start the game

Start it with the mod loader (GU17 or newer), load a save and go to your map.

## What your mod needs

SBR doesn't make a map for you. You bring your own map and session, plus the things below. Give your buildings `<AssociatedRegions>Mod1</AssociatedRegions>`. Mod1 is a spare region slot in the game, and every Enclave uses it. The same goes for your map template: `<TemplateRegion>Mod1</TemplateRegion>`.

### A Region card

Your session points at your own Region. Copy a whole vanilla one, such as Region South America (5000001), give it your GUID, and change these lines. They hook up SBR's roads and quays.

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

Make your tab and add it to the Mod1 menu. The menu has two views, so add it to both.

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

Open `SBR2_log.txt`. It's in the game's `logs` folder, or in `Documents/Anno 1800/logs`. You want to see this:

```
2026-01-01 12:00:00 | sbr | enclave_ok mod=your_mod_id session=1999000000 name=Example Isle region=Mod1 content=3
2026-01-01 12:00:00 | sbr | enclave_scan loaded=1 accepted=1 skipped=0 addons=0
```

`enclave_skip` means your file was thrown out. `enclave_warn` means it was read but something in it was ignored. SBR doesn't show anything in game, and it can't tell if a GUID is wrong, so check those yourself.

## Common mistakes

1. **No line about your mod.** Check the path `data/sbr/enclave.json`, that the folder has a `modinfo.json`, and that your mod and SBR are loaded.
2. `bad_json`. Remove comments and trailing commas.
3. `unsupported_format:1`. Write `"sbr_enclave_format": 2`.
4. `base_game_guid:...`. That number is below 1,000,000,000. Use your own.
5. `duplicate_guid:...`. You listed something twice. Only a tab may be in `tabs` and one other list.
6. `unknown_tier:...`. A row uses a name that isn't in `tiers`.
7. `mod_id_mismatch:expected=...`. Fix `mod_id` or delete it.
8. **The log is fine but your tab is missing.** It's in `tabs` only. Add it to `start` or `population`.
9. **No quay, railway, canal or snow road.** They stay closed unless `network` opens them.
10. **A building shows up too early.** SBR doesn't lock your own waiting items. Give the asset `<Locked />`.

## Publishing

Ship SBR as real files, not a link, in the folder `[Shared] session_based_regions`. Then name it in both lists of your mod's `modinfo.json`:

```jsonc
"ModDependencies": ["session_based_regions"],
"LoadAfterIds": ["session_based_regions"]
```

The folder has the brackets, the ID doesn't. If several mods carry SBR, the loader uses the newest version.
