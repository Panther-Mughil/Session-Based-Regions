# Extras

Optional blocks you can copy. GUIDs starting with `1999` are made up. Put the XML inside `<ModOps>` if it isn't already, and load your mod after `session_based_regions`.

## Tooltip row with your Enclave's name

This adds your name and icon to the "can be Produced in" tooltip of the goods you make. SBR already adds "Constructable only in Enclaves" to buildings for you.

Put this in `data/infotips/export.bin.xml`:

```xml
<ModOps>
  <Include File="infotips_region.include.xml" />
</ModOps>
```

Put this in `data/infotips/infotips_region.include.xml`. Swap 1999000000 for your session's GUID and 1999000100 and 1999000101 for your goods, and set the inner `ChildCount` to the number of goods.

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

SBR has no people of yours in its incident lists, so add them. In these three blocks, swap 1999000001 for your workforce GUID in the first two and your population level GUID in the last. This one lets your workers ride the commuter pier.

```xml
<ModOp Type="add" GUID="501065"
    Condition="!~/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList/Item[Workforce='1999000001']"
    Path="/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList">
    <Item>
        <Workforce>1999000001</Workforce>
    </Item>
</ModOp>
```

This gives their workforce a value.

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

This lets fires start once you have enough of them. Do the same under `Riot`, `Illness` and `Explosion`.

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

This adds a city level for your people, and you add one row per level you want.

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

SBR puts seagulls, small fish, blue whales and orcas in every Enclave, so place any other animals on your own map (not tested yet).

## Tourists

This puts your specialist in the common reward list; the other lists are 2001229871 to 2001229874.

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

This makes your farm get the botanical garden bonus; you bring your own garden building, and the other bonuses are 2001229861 to 2001229864.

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

This puts your own goods list (1999000300 here) at the top of SBR's All Goods list (2001229841).

```xml
<ModOp Type="addPrevSibling" GUID="2001229841" Path="/Values/ProductList/List/Item[Product='502022']">
  <Item><Product>1999000300</Product></Item>
</ModOp>
```

The other lists work the same way, each before its own first entry: Consumer Goods (2001229842) before 502000, Construction Materials (2001229843) before 501957, Raw Materials (2001229844) before 502050, Agricultural Products (2001229845) before 502038, Intermediate Products (2001229846) before 502044.

## Your own ornament tab

This puts your tab next to Ornaments, behind the tree button; make the tab the same way as a build menu tab.

```xml
<ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsSource/Categories">
  <Item><Category>1999000012</Category></Item>
</ModOp>
<ModOp Type="add" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsCategory/Categories">
  <Item><Category>1999000012</Category></Item>
</ModOp>
```

## Mines, clay and oil

Each Enclave brings its own slot buildings and names them under `SlotBuildings` in its Region, for example your clay pit under `Clay`.

```xml
<SlotBuildings>
  <Clay>
    <Building>1999000400</Building>
  </Clay>
</SlotBuildings>
```
