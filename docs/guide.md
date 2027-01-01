# Guide

This guide takes you from an empty folder to a complete new map with its own build menu. SBR calls such a map an **Enclave**. You need to know how to make a small Anno 1800 mod: editing XML files and reading a log. You don't need to program.

## Words used here

- **SBR**: Session Based Regions, the helper mod this guide is about.
- **GUID**: the number that names one thing in the game. GUIDs here that start with `1999` are made up, so use your own.
- **Asset**: one thing in the game's data, such as a building or a good. Each asset has a GUID.
- **ModOp**: one XML instruction that changes the game's data when your mod loads.
- **Session**: a map you can travel to.
- **Region slot**: a category of maps. The base game leaves one spare, called **Mod1**, and every Enclave uses it.
- **Trigger**: a rule in the game that does something when a condition is met.

## The pages

| Page | What it covers |
|---|---|
| This page | SBR in your mod, your Enclave file, the log, publishing |
| [Settings](settings.md) | Every field of the Enclave file, every reason a file is refused, add-ons |
| [Your map](map.md) | Session, region card, trading post, map template, islands, texts |
| [People and buildings](population.md) | Population, menu tabs, buildings, triggers, fertilities |
| [Base-game lists](lists.md) | Every list of the base game your Enclave has to join |
| [Checklist](checklist.md) | Things to know, common mistakes, final checklist |
| [Extras](extras.md) | Optional blocks to copy |
| [GUIDs](guids.md) | The numbers SBR keeps for itself |

## What SBR does and what you bring

SBR shows the items of the Enclave you are standing in and locks the items of other Enclaves. It also gives every Enclave ready-made roads, quays, ornaments, goods lists and fire and illness rules.

SBR does **not** make your map. You bring the session, the region card, the trading post, the islands, the people, the buildings, the menu tabs and the texts.

Two real Enclaves are used as examples in this guide: **Land of Harvests**, whose map is Marudia, and **The Clove Monsoon**, whose map is Zinjira.

Normal games, co-op and add-ons are still untested. SBR has been tested in creative mode.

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

You need SBR version 1.0.6 or newer, because older versions can't read the file format used here.

Your `data/sbr/enclave.json` goes in the top folder of your mod, next to your `modinfo.json`. Your mod may have sub-folders with their own `modinfo.json`, but the Enclave file is not needed in them.

## Step 2: Write your Enclave file

Create `data/sbr/enclave.json`. It is plain JSON (a simple text format with `{ }`, `[ ]` and quotes), so comments and trailing commas aren't allowed. SBR checks it strictly: one mistake refuses the whole file, and the log lists every mistake with its key and value.

The **Enclave file** tells SBR which things in the menu are yours. A very small file can look like this, with one tab and two buildings that are open right away:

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

`session` is the GUID of your map's session. `mod_id` must be the same as the `ModID` (your mod's short name) in your `modinfo.json`. Notice that the tab appears twice: listing it in `tabs` marks it as yours, and listing it in an opening list opens it.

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

`population_levels` gives your population levels short names. Each `open_at_population` row then says how many of those people you need before certain things open. A count is the highest number of people of that level you have ever had.

### Goods and `never_lock`

Put goods, goods lists and fertilities (what can grow on an island) in `never_lock`, which SBR never locks and never opens, even in creative mode. Use `never_lock` only for goods and similar things, never for buildings or tabs. All Enclaves share one menu, and a tab shows on every Enclave as long as one building in it is open. Any number of Enclaves can list the same thing in `never_lock`, and base-game goods of any number, such as Bananas (120041) or Rice (1440200), are fine there.

### Which condition should I use?

| You want something to open... | Use |
|---|---|
| as soon as the player visits | `open_at_start` |
| when enough people live there | `open_at_population` |
| when your quest or story says so | `open_by_switch` |
| only when two or more things are true | `open_when_all` |
| through your own trigger, which does more than SBR can | `open_by_trigger` |
| never: it is a good or a fertility | `never_lock` |

Start with `open_at_start` and `open_at_population`. They cover most mods. Put each item in **one** of these lists only.

A **switch** is an asset of the kind `FeatureUnlock`: an invisible yes-or-no flag in the game. Your mod's switch can open itself when a condition is met, or your quest can open it. This real one opens at 300 Old World Workers (15000001), and starts The Clove Monsoon's story:

```xml
<ModOps>
  <!-- next to ThePassage SessionDiscovery Condition (114115) -->
  <ModOp Type="addNextSibling" GUID="114115">
    <Asset>
      <Template>FeatureUnlock</Template>
      <Values>
        <Standard>
          <!-- your own switch -->
          <GUID>2001203462</GUID>
          <Name>clove_story_unlock</Name>
        </Standard>
        <Locked />
        <Trigger>
          <TriggerCondition>
            <Template>ConditionPlayerCounter</Template>
            <Values>
              <Condition />
              <ConditionPlayerCounter>
                <PlayerCounter>PopulationByLevel</PlayerCounter>
                <Context>15000001</Context>
                <CounterAmount>300</CounterAmount>
              </ConditionPlayerCounter>
            </Values>
          </TriggerCondition>
          <ResetTrigger>
            <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
            <Values>
              <EmptyAutoCreateValue />
            </Values>
          </ResetTrigger>
        </Trigger>
        <TriggerSetup />
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

An `open_by_switch` row would then name it: `{ "switch": 2001203462, "items": [ ... ] }`. Switches haven't been tested in game with SBR yet, and neither has `open_when_all`.

### Base-game population levels

`population_levels` also accepts the base game's own population levels. Use these numbers in `open_at_population`, `open_when_all` and `roads`. SBR does not lock, unlock or claim them, so any number of Enclaves can use the same one. The base game's population levels are:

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

The count is the highest number of people ever reached in that level. SBR can't tell a wrong number from a right one, so copy the numbers from this table. Base-game levels haven't been tested in game yet.

### Your own triggers

SBR opens your `open_at_start` and `open_at_population` items by itself, and switch items too. That hasn't been tested in a normal game, so both example mods also have their own unlock triggers with the same counts. See [People and buildings](population.md#triggers). The trigger and the Enclave file must [carry the same level and count](population.md#keep-the-numbers-the-same).

`open_by_trigger` is different. SBR leaves those items alone inside your Enclave, but it locks them in other Enclaves and can't open them again. So your trigger must repeat on your map, with a session condition and a reset. If it can't, use `open_by_switch`.

Every item SBR should hold back until its turn needs `<Locked />` in its asset. Otherwise it is open from the first day.

## Step 3: Start the game

Start the game, load a save and travel to your map. The mod loader has been built into the game since Game Update 17.

## Step 4: Read the log

Open `SBR2_log.txt`. It is in the game's `logs` folder, or in `Documents/Anno 1800/logs`. SBR shows no message in the game.

A file that loaded looks like this:

```
2026-01-01 12:00:00 | sbr | enclave_ok mod=your_mod_id session=1999000000 name=Example Isle region=Mod1 content=3
2026-01-01 12:00:00 | sbr | enclave_scan loaded=1 accepted=1 skipped=0 addons=0
```

`content` counts the things your file lists, apart from `never_lock`. When you are standing in your Enclave and something opens or locks, a line with `apply` shows it.

### A refused file

One mistake refuses the whole file. This broken file has five:

```text
{
  "sbr_enclave_format": 3,
  "mod_id": "your_mod_id",
  "session": 1999000000,
  "name": "Example Isle",
  "population_levels": { "settler": 1999000001 },
  "tabs": [1999000010, 1999000011],
  "open_at_start": [1999000010, 1999000020, 1999000020],
  "open_at_population": [{ "level": "trader", "count": 100, "items": [1999000030] }],
  "never_lock": [120041],
  "roads": { "mystery_road": "start" },
  "tier_good": [1999000040]
}
```

SBR wrote this (times and folders shortened):

```
sbr | enclave_refused path=.../YourMod/data/sbr/enclave.json mod=your_mod_id mistakes=5
sbr | enclave_refused_reason mod=your_mod_id key=tier_good value=[1999000040] reason=old_key use never_lock
sbr | enclave_refused_reason mod=your_mod_id key=roads.mystery_road value="start" reason=unknown_road the road names are dirt_road, brick_road, snow_road, quay, railway, canal
sbr | enclave_refused_reason mod=your_mod_id key=open_at_start[3] value=1999000020 reason=duplicate_guid already open_at_start
sbr | enclave_refused_reason mod=your_mod_id key=open_at_population[1].level value="trader" reason=unknown_level name it in population_levels
sbr | enclave_refused_reason mod=your_mod_id key=tabs[2] value=1999000011 reason=tab_not_opened add it to open_at_start, open_at_population, open_by_switch, open_when_all or open_by_trigger
sbr | enclave_scan loaded=1 accepted=0 skipped=1 addons=0
```

Read each `reason` line like this: `key` is the place in your file (`[3]` means the third entry), `value` is what is there, and `reason` says what is wrong. Here:

1. `tier_good` is an old field name.
2. `mystery_road` is not a road name; the six names are in [Settings](settings.md#roads).
3. The same number is listed twice.
4. No level called `trader` is named in `population_levels`.
5. A tab is listed but nothing opens it.

Fix all lines, then start the game again. [Settings](settings.md#why-a-file-is-refused) lists every reason.

## Publishing

Put the SBR folder in your release zip as real files, not as a link, and use SBR 1.0.6 or newer. Then add SBR to both of these lists in your mod's `modinfo.json`:

```jsonc
"ModDependencies": ["session_based_regions"],
"LoadAfterIds": ["session_based_regions"]
```

Only the folder name has the brackets; the ID doesn't. Players never install SBR on its own. If several mods include SBR, the mod loader uses the newest version.

Before you release, go through the [checklist](checklist.md).
