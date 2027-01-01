# Extras

Here are some optional blocks you can copy into your mod. What every Enclave needs is on [People and buildings](population.md) and [Base-game lists](lists.md). GUIDs starting with `1999` are made up. If a block isn't already inside `<ModOps>`, wrap it yourself, and make sure your mod loads after `session_based_regions`.

## Tooltip row with your Enclave's name

This adds your Enclave's name and icon to the "can be Produced in" tooltip of your goods. SBR already adds "Constructable only in Enclaves" to your buildings.

Put this in `data/infotips/export.bin.xml`:

```xml
<ModOps>
  <Include File="infotips_region.include.xml" />
</ModOps>
```

Put this in `data/infotips/infotips_region.include.xml`. The block sits next to the row of Region Colony02 (114327), and its text 11477 is the game's own. Replace 1999000000 with your session's GUID, and 1999000100 and 1999000101 with your goods. Then set one `ChildCount` to the number of goods you listed: the one directly above the first `ExpectedValueInt` group, marked with a comment.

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
          <!-- Set this to the number of goods. -->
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
        <IconGUID>1999000000</IconGUID>
        <Style />
      </Icon>
      <Text>
        <TextGUID>1999000000</TextGUID>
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

## Fire, riot and illness

SBR's incident lists don't include your people, so you need to add them. In the first two blocks, replace 1999000001 with your workforce GUID, and in the third with your population level GUID. The first block lets your workers use the commuter pier. The three assets changed are ObjectmenuCommuterHarbourScene (501065), GoodValueBalancing (142977) and GeneralIncidentConfiguration (2001023).

```xml
<ModOp Type="add" GUID="501065"
    Condition="!~/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList/Item[Workforce='1999000001']"
    Path="/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList">
    <Item>
        <Workforce>1999000001</Workforce>
    </Item>
</ModOp>
```

The second gives their workforce a value.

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

The third lets fires break out once enough of these people live there. Do the same under `Riot`, `Illness` and `Explosion`.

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

## Attractiveness (CitySizes)

This adds a city level for your people, in HappinessBalancing (141576). Add one entry for each level you want.

```xml
<ModOp Type="add" GUID="141576" Path="/Values/HappinessFeature/AttractivenessConfig/Region/Mod1/CitySizes">
  <Item>
    <Population>1999000001</Population>
    <Amount>150</Amount>
    <RequiredAttractivenessLevel>Fair</RequiredAttractivenessLevel>
  </Item>
</ModOp>
```

## Animals

Every Enclave already has SBR's seagulls, small fish, blue whales and orcas. Place any other animals on your own map, although this hasn't been tested yet.

## Tourists

This adds your specialist to Enclave Visiting Specialists (Common) (2001229870). The other reward lists are Uncommon (2001229871), Rare (2001229872), Epic (2001229873) and Legendary (2001229874).

```xml
<ModOp Type="add" GUID="2001229870"
    Condition="!~/Values/RewardPool/ItemsPool/Item[ItemLink='1999000200']"
    Path="/Values/RewardPool/ItemsPool">
    <Item>
        <ItemLink>1999000200</ItemLink>
    </Item>
</ModOp>
```

## Garden bonuses

This gives your farm a botanical garden bonus, but you need to bring your own garden building. The block below uses Enclave Amazonas Garden Bonus (2001229860). The others are Near East (2001229861), Subalpine (2001229862), Andean (2001229863) and Enchanted (2001229864).

```xml
<ModOp Type="add" GUID="2001229860"
    Condition="!~/Values/ItemEffect/EffectTargets/Item[GUID='1999000100']"
    Path="/Values/ItemEffect/EffectTargets">
    <Item>
        <GUID>1999000100</GUID>
    </Item>
</ModOp>
```

## Goods lists

This puts your own goods list, 1999000300 in the example, at the top of SBR's All Goods list (2001229841), before the base game's JornaleroUnlockGoods (502022).

```xml
<ModOp Type="addPrevSibling" GUID="2001229841" Path="/Values/ProductList/List/Item[Product='502022']">
  <Item><Product>1999000300</Product></Item>
</ModOp>
```

The other lists work the same way. Insert yours before the first entry of each: Consumer Goods (2001229842) before JornaleroConsumerGoods (502000), Construction Materials (2001229843) before ConstructionMaterials (501957), Raw Materials (2001229844) before RawMaterials_SouthAmerica (502050), Agricultural Products (2001229845) before AgriculturalGoods_SouthAmerica (502038), Intermediate Products (2001229846) before IntermediateGoods_SouthAmerica (502044).

## Your own ornament tab

This places a tab of your own next to Ornaments, behind the tree button, in the game's ConstructionMenu (25000035). You create it just like a build menu tab.

```xml
<ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsSource/Categories">
  <Item><Category>1999000012</Category></Item>
</ModOp>
<ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsCategory/Categories">
  <Item><Category>1999000012</Category></Item>
</ModOp>
```

## Mines, clay and oil

Each Enclave needs its own slot buildings, listed under `SlotBuildings` in its Region. A clay pit, for example, goes under `Clay`.

```xml
<SlotBuildings>
  <Clay>
    <Building>1999000400</Building>
  </Clay>
</SlotBuildings>
```
