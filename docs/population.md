# People and buildings

The parts that live on your map. As on [Your map](map.md), copy a complete base-game asset and then change it. The numbers here are Marudia's, from Land of Harvests, unless it says otherwise.

## Population

You need three things for each kind of people:

- a **population level** (`PopulationLevel7`): Marudia has Uzhavar (2001202021) and Vanigar (2001202031),
- a **workforce** good for the jobs they do (a `Product` with `<IsWorkforce>1</IsWorkforce>`), such as Uzhavar Workforce (2001202027),
- a **residence** building, such as the Uzhavar Residence (2001202104).

Then one **population group** holds your levels and says they belong to Mod1:

```xml
<ModOps>
  <!-- next to Colony01 Population (15000083) -->
  <ModOp Type="addNextSibling" GUID="15000083">
    <Asset>
      <Template>PopulationGroup7</Template>
      <Values>
        <Standard>
          <GUID>2001202020</GUID>
          <Name>Marudia Population</Name>
        </Standard>
        <Text>
          <LocaText>
            <English>
              <Text>Population: Marudia</Text>
              <Status>Exported</Status>
            </English>
          </LocaText>
        </Text>
        <PopulationGroup7>
          <PopulationLevels>
            <Item>
              <Level>2001202021</Level>
            </Item>
            <Item>
              <Level>2001202031</Level>
            </Item>
          </PopulationLevels>
          <Regional>Mod1</Regional>
        </PopulationGroup7>
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

Name the same level numbers in `population_levels` in your [Enclave file](settings.md#population_levels). Then join the [base-game lists](lists.md) for workers and needs.

## Buildings

Every building of yours needs the Mod1 tag, or you can't place it on your map:

```xml
<Building>
  <AssociatedRegions>Mod1</AssociatedRegions>
</Building>
```

- **Each Enclave brings its own buildings.** One building can't be shared by two Enclaves. Make your own copy, with your own number, that produces the same good. This is also true for markets, warehouses, fire stations and other services: the base game's are not tagged Mod1.
- **Goods can be shared.** Two Enclaves may make the same good.
- **Lock what must wait.** Give each building that opens later `<Locked />`.
- **Roads, quays and ornaments come from SBR.** You don't make them.

## Build menu tabs

Make your own tab (`ConstructionCategory`) and add it to the Mod1 menu. The menu has two views, sorted by people (`Tier`) and by building type (`BuildingCategory`), so a tab usually goes into one of them; a tab in both shows in both.

```xml
<ModOps>
  <!-- next to "sa construction menu 3 (tier)" (5466) -->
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
  <!-- the game's ConstructionMenu (25000035) -->
  <ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/CategoryMode/Tier/Categories">
    <Item><Category>1999000010</Category></Item>
  </ModOp>
  <ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/CategoryMode/BuildingCategory/Categories">
    <Item><Category>1999000010</Category></Item>
  </ModOp>
</ModOps>
```

List the tab in `tabs` and in an opening list of your Enclave file.

## Triggers

SBR opens your items by itself, but a trigger of your own does things SBR doesn't: grey previews, goods, and goods in creative mode. Every example below has the same three parts:

1. a **session condition** (`ConditionActiveSession`), so it only works on your map,
2. the real condition in a `SubTrigger`,
3. a **reset** that arms it again after two seconds, so it works again when you come back.

Without the session condition, the trigger also opens your things on other maps. Without the reset, it fires once and never again.

### Unlock at a population count

This one opens two production chains, Koozh (2001202160) and Veshti (2001202161), at 50 Uzhavar, and shows the next one, Kallu (2001202163), as a grey preview:

```xml
<ModOps>
  <!-- next to the trigger "intermediate moderate 1.0" (130248) -->
  <ModOp Type="addNextSibling" GUID="130248">
    <Asset>
      <Template>Trigger</Template>
      <Values>
        <Standard>
          <GUID>2001202283</GUID>
          <Name>Marudia Uzhavar population 50</Name>
        </Standard>
        <Trigger>
          <TriggerCondition>
            <Template>ConditionActiveSession</Template>
            <Values>
              <Condition />
              <ConditionActiveSession>
                <ActiveSession>2001202000</ActiveSession>
              </ConditionActiveSession>
            </Values>
          </TriggerCondition>
          <TriggerActions>
            <Item>
              <TriggerAction>
                <Template>ActionUnlockAsset</Template>
                <Values>
                  <Action />
                  <ActionUnlockAsset>
                    <UnlockAssets>
                      <Item>
                        <Asset>2001202160</Asset>
                      </Item>
                      <Item>
                        <Asset>2001202161</Asset>
                      </Item>
                    </UnlockAssets>
                    <UnhideAssets>
                      <Item>
                        <Asset>2001202163</Asset>
                      </Item>
                    </UnhideAssets>
                  </ActionUnlockAsset>
                </Values>
              </TriggerAction>
            </Item>
          </TriggerActions>
          <SubTriggers>
            <Item>
              <SubTrigger>
                <Template>AutoCreateTrigger</Template>
                <Values>
                  <Trigger>
                    <TriggerCondition>
                      <Template>ConditionPlayerCounter</Template>
                      <Values>
                        <Condition />
                        <ConditionPlayerCounter>
                          <PlayerCounter>PopulationByLevel</PlayerCounter>
                          <Context>2001202021</Context>
                          <CounterAmount>50</CounterAmount>
                        </ConditionPlayerCounter>
                      </Values>
                    </TriggerCondition>
                  </Trigger>
                </Values>
              </SubTrigger>
            </Item>
          </SubTriggers>
          <ResetTrigger>
            <Template>AutoCreateTrigger</Template>
            <Values>
              <Trigger>
                <TriggerCondition>
                  <Template>ConditionTimer</Template>
                  <Values>
                    <Condition />
                    <ConditionTimer>
                      <TimeLimit>2000</TimeLimit>
                    </ConditionTimer>
                  </Values>
                </TriggerCondition>
              </Trigger>
            </Values>
          </ResetTrigger>
        </Trigger>
        <TriggerSetup>
          <AutoRegisterTrigger>1</AutoRegisterTrigger>
        </TriggerSetup>
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

### A preview only

To only show items grey, leave `UnlockAssets` out and use just `UnhideAssets`, with the same session condition and reset. A preview trigger without them does not bring its preview back.

### Creative mode

Creative mode opens your buildings and tabs, but SBR never opens anything in `never_lock`. If one of those things stays locked, give your mod a creative trigger: the same shape as above, with `ConditionIsCreativeMode` as the condition in the `SubTrigger`, and the locked things in `UnlockAssets`. Land of Harvests has one (2001202290), which also opens its Therukoothu Theatre (2001202086), a `never_lock` entry.

### Keep the numbers the same

One unlock is written in two places:

- your trigger opens the item, and can show its grey preview first,
- your Enclave file tells SBR when to open it, so SBR can close it on other maps and open it again when the player comes back.

The level and the count must be the same in both. If they differ, the item opens at whichever comes first, which is usually too early.

Use the count of the trigger that lists the item under `UnlockAssets`. A trigger that lists it under `UnhideAssets` only shows the grey preview.

For example, item 1999000030 shows grey at 20 settlers and opens at 40. Your triggers have:

| Trigger | `CounterAmount` | The item is listed under |
|---|---|---|
| Preview | 20 | `UnhideAssets` |
| Unlock | 40 | `UnlockAssets` |

So your Enclave file says 40:

```json
"open_at_population": [{ "level": "settler", "count": 40, "items": [1999000030] }]
```

Here `settler` is the name you gave, in `population_levels`, to the level your trigger names in `Context`. When you change a count, change it in both places.

## Fertilities

A **fertility** is what can grow on an island. Add a `Fertility` asset, list it under `<AllowedFertilities>` on your region card, and add it to the minimap list (see [Base-game lists](lists.md#fertility-order)). Put it in `never_lock`.

```xml
<ModOps>
  <!-- next to Grain Fertility (1010571) -->
  <ModOp Type="addNextSibling" GUID="1010571">
    <Asset>
      <Template>Fertility</Template>
      <Values>
        <Standard>
          <GUID>2001202230</GUID>
          <Name>Pearl_Millet_Fertility</Name>
          <IconFilename>data/graphics/icons/icon_pearl_millet.png</IconFilename>
        </Standard>
        <Text>
          <LocaText>
            <English>
              <Text>Pearl Millet Fertility</Text>
              <Status>Exported</Status>
            </English>
          </LocaText>
        </Text>
        <Fertility />
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

Next: [Base-game lists](lists.md).
