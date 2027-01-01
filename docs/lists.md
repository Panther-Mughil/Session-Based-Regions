# Base-game lists

The game keeps many lists, such as "all maps on the world map". A new map is invisible to them until you add it. This page has every list the example mods join, and a few optional ones.

Each block adds your entry with a ModOp. The `Condition` (a test that must be true for the ModOp to run) stops the entry being added twice. Marudia numbers are used unless it says otherwise: session 2001202000, levels Uzhavar (2001202021) and Vanigar (2001202031), workforces 2001202027 and 2001202037. Put blocks inside `<ModOps>`.

## Your map

### Session list (501680, SessionScene)

Gives your map its icon, name and picture in the map switcher.

```xml
<ModOp Type="add" GUID='501680' Condition="!~/Values/SessionScene/SessionList/Item[Session='2001202000']" Path="/Values/SessionScene/SessionList">
  <Item>
    <Session>2001202000</Session>
    <!-- your icon and background pictures, as Icon assets -->
    <Icon>2001202004</Icon>
    <Text>2001202000</Text>
    <Background>2001202003</Background>
  </Item>
</ModOp>
```

The pictures are `Icon` assets added next to the base game's Globe Icon (501342), Europe Background (501683) and EuropeCardBackground (500875).

### World map (180036, WorldMap)

Puts your map on the world map.

```xml
<ModOp Type="add" GUID='180036' Condition="!~/Values/WorldMap/ReleaseSessions/Item[Session='2001202000']" Path="/Values/WorldMap/ReleaseSessions">
  <Item>
    <Session>2001202000</Session>
  </Item>
</ModOp>
```

### Co-op icons (500927, SideNotificationsArchiveScene)

Shows your map's icon in co-op messages.

```xml
<ModOp Type="add" GUID='500927' Condition="!~/Values/SideNotificationsArchive/CoopSessionIcons/Item[Session='2001202000']" Path="/Values/SideNotificationsArchive/CoopSessionIcons">
  <Item>
    <Session>2001202000</Session>
    <Icon>data/ui/2kimages/main/icons/icon_session_marudia.png</Icon>
  </Item>
</ModOp>
```

### Creative start (9470, SinglePlayerCreativeMode)

Loads your map when a creative game starts. The game starts on the **last** map in this list, which is the Old World (180023), so add yours before it.

```xml
<ModOp Type="addPrevSibling" GUID="9470" Condition="!~/Values/GameSetup/Maps/Item[Asset='2001202000']" Path="/Values/GameSetup/Maps/Item[Asset='180023']">
  <Item>
    <Asset>2001202000</Asset>
  </Item>
</ModOp>
```

### Keyboard shortcut and population order (2001271, GlobalGUIBalancing)

This one asset holds both: the key that jumps to your map, and the order of people in the interface.

```xml
<ModOp Type="add" GUID="2001271" Condition="!~/Values/GUIConfig/KeyBindings/Item[Identifier='2001202000']" Path="/Values/GUIConfig/KeyBindings">
  <Item>
    <KeyTypes>Keypad 0</KeyTypes>
    <Command>TextSources.TextSourceRoots.Interface.JumpToSession(2001202000)</Command>
    <!-- your text asset "Enter Marudia" -->
    <Text>2001202001</Text>
    <Active>Session;WorldMap</Active>
    <Identifier>2001202000</Identifier>
    <AvailableOnPlatforms>PC;Xbox;PS;Stadia</AvailableOnPlatforms>
  </Item>
</ModOp>
<!-- after Obreros (15000006) -->
<ModOp Type="addNextSibling" GUID="2001271" Path="/Values/GUIConfig/PopulationLevelList/Item[PopulationLevel='15000006']">
  <Item>
    <PopulationLevel>2001202021</PopulationLevel>
  </Item>
  <Item>
    <PopulationLevel>2001202031</PopulationLevel>
  </Item>
</ModOp>
```

Choose a free key if `Keypad 0` is taken by another of your maps.

### Travel times

Your session lists the maps a ship can come from (`TransferData`, see [Your map](map.md#session)). To let ships travel **to** your map, add your session to the other maps as well. The Clove Monsoon adds one block like this for each of the Old World (180023), the New World (180025), Cape Trelawney (110934), Enbesa (112132) and the Arctic (180045):

```xml
<ModOp Type="add" GUID="180023" Condition="!~/Values/Session/TransferData/Item[Session='2001203300']" Path="/Values/Session/TransferData">
  <Item>
    <Session>2001203300</Session>
    <!-- milliseconds -->
    <Duration>270000</Duration>
    <Direction>SouthEast</Direction>
  </Item>
</ModOp>
```

## People and workers

Two blocks below use The Clove Monsoon's numbers: level Waswahili (2001203010) and Waswahili Workforce (2001203041).

### Worker order in the top bar (25000121, IslandBarScene)

```xml
<ModOp Type="addNextSibling" GUID="25000121" Path="/Values/IslandBarScene/WorkforceOrder/Item[WorkforceEntry='1010367']">
  <Item>
    <WorkforceEntry>2001202027</WorkforceEntry>
  </Item>
  <Item>
    <WorkforceEntry>2001202037</WorkforceEntry>
  </Item>
</ModOp>
```

The number in the path is the base game's `colony workforce 2` (1010367): your workers appear after it.

### Worker menu (25000087, WorkforceMenu)

The first block lists your workforces. The second gives your factories, such as Pearl_Millet_Farm (2001202108), the working-conditions slider.

```xml
<ModOp Type="add" GUID="25000087" Condition="!~/Values/WorkforceMenu/WorkforceList/Item[Asset='2001202027']" Path="/Values/WorkforceMenu/WorkforceList">
  <Item>
    <Asset>2001202027</Asset>
  </Item>
  <Item>
    <Asset>2001202037</Asset>
  </Item>
</ModOp>
<ModOp Type="add" GUID="25000087" Condition="!~/Values/WorkforceMenu/BoostableFactories/Item[Factory='2001202108']" Path="/Values/WorkforceMenu/BoostableFactories">
  <Item>
    <Factory>2001202108</Factory>
  </Item>
</ModOp>
```

### Commuter pier (501065, ObjectmenuCommuterHarbourScene)

Lets your workers commute between your islands.

```xml
<ModOp Type="add" GUID="501065" Condition="!~/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList/Item[Workforce='2001202027']" Path="/Values/ObjectmenuCommuterHarbourScene/WorkforceToRegion/Mod1/WorkforceList">
  <Item>
    <Workforce>2001202027</Workforce>
  </Item>
</ModOp>
```

### Worker value (142977, GoodValueBalancing)

Gives each workforce a worth. The Clove Monsoon uses the base game's New World values, 1.262857 for the first level and 3.00122 for the second.

```xml
<ModOp Type="add" GUID="142977" Condition="!~/Values/GoodValueBalancing/WorkforceData/Mod1/Tiers/Item[WorkforceGUID='2001203041']" Path="/Values/GoodValueBalancing/WorkforceData/Mod1/Tiers">
  <Item>
    <WorkforceValue>1.262857</WorkforceValue>
    <WorkforceGUID>2001203041</WorkforceGUID>
  </Item>
</ModOp>
```

### Fire, riot, illness and explosions (2001023, GeneralIncidentConfiguration)

Your people can't have accidents until you list them. Use the same pattern under `Fire`, `Riot`, `Illness` and `Explosion`.

```xml
<ModOp Type="add" GUID="2001023" Condition="!~/Values/GeneralIncidentConfiguration/PerRegionUnlocks/Mod1/IncidentUnlocks/Fire/AreaPopulationUnlocks/Item[Population='2001203010']" Path="/Values/GeneralIncidentConfiguration/PerRegionUnlocks/Mod1/IncidentUnlocks/Fire/AreaPopulationUnlocks">
  <Item>
    <!-- Waswahili, the first Clove Monsoon level -->
    <Population>2001203010</Population>
    <Amount>200</Amount>
  </Item>
</ModOp>
```

### Residents' needs screen (25000118, ObjectmenuResidenceScene)

Without this, clicking a house shows no happiness part.

```xml
<ModOp Type="add" GUID="25000118" Condition="!~/Values/ObjectmenuResidenceScene/HappinessConfigs/Item[PopulationLevel='2001202021']" Path="/Values/ObjectmenuResidenceScene/HappinessConfigs">
  <Item>
    <PopulationLevel>2001202021</PopulationLevel>
    <!-- DefaultHappinessUIConfig -->
    <AssignedConfig>502287</AssignedConfig>
  </Item>
</ModOp>
```

## Goods

### Goods search (501962, KeywordFilter)

Lets the player search goods by your population level or map. Each entry names a word (your level or session) and the goods lists (`ProductList` assets) it shows.

```xml
<ModOp Type="add" GUID="501962" Condition="!~/Values/KeywordFilter/Keywords/Item[Keyword='2001202000']" Path="/Values/KeywordFilter/Keywords">
  <Item>
    <!-- your session -->
    <Keyword>2001202000</Keyword>
    <!-- your goods list -->
    <ProductList>2001202498</ProductList>
  </Item>
</ModOp>
```

### Warehouse goods (120055, StandardProductStorageList)

Lets warehouses store your goods. One block for each good; the example is Koozh (2001202060).

```xml
<ModOp Type="add" GUID="120055" Condition="!~/Values/ProductStorageList/ProductList/Item[Product='2001202060']" Path="/Values/ProductStorageList/ProductList">
  <Item>
    <Product>2001202060</Product>
  </Item>
</ModOp>
```

### SBR's goods lists (2001229841 to 2001229846)

These feed the goods filter in your trading post and trade routes. Add each good to **All Goods** (2001229841) and to its own group, such as Consumer Goods (2001229842). [Extras](extras.md#goods-lists) shows how to add a whole list of yours at the top instead.

```xml
<ModOp Type="add" GUID="2001229841" Path="/Values/ProductList/List" Condition="!~/Values/ProductList/List/Item[Product='2001202060']">
  <Item>
    <Product>2001202060</Product>
  </Item>
</ModOp>
<ModOp Type="add" GUID="2001229842" Path="/Values/ProductList/List" Condition="!~/Values/ProductList/List/Item[Product='2001202060']">
  <Item>
    <Product>2001202060</Product>
  </Item>
</ModOp>
```

### Fertility order

The minimap shows a fertility only if it is in MinimapScene (500204). Land of Harvests adds its fertilities after Banana Fertility (120040):

```xml
<ModOp Type="addNextSibling" GUID="500204" Path="/Values/MinimapScene/FertilityOrder/Item[GUID='120040']" Condition="!~/Values/MinimapScene/FertilityOrder/Item[GUID='2001202230']">
  <Item>
    <GUID>2001202230</GUID>
  </Item>
</ModOp>
```

## Specialists and items

### Specialist lists

Specialists and items affect the buildings on an `ItemEffectTargetPool` (a list of buildings). The base game's lists don't know your buildings. Add each building to the lists its base-game original is in. Land of Harvests adds its houses to lists such as `all residences EU & SA + Africa & Scholar` (190762) and `All SA Residences` (25677). Here both houses, Uzhavar Residence (2001202104) and Vanigar Residence (2001202106), join the first:

```xml
<ModOp Type="add" GUID="190762" Condition="!~/Values/ItemEffectTargetPool/EffectTargetGUIDs/Item[GUID='2001202104']" Path="/Values/ItemEffectTargetPool/EffectTargetGUIDs">
  <Item>
    <GUID>2001202104</GUID>
  </Item>
  <Item>
    <GUID>2001202106</GUID>
  </Item>
</ModOp>
```

## Optional lists

### Item search (26026, ItemSearchConfig)

Lets items be searched by your residences. The Clove Monsoon adds its two (2001203073 and 2001203074):

```xml
<ModOp Type="add" GUID="26026" Condition="!~/Values/ItemSearchConfig/SearchCategories/Residents/SubCategories/Item[SubCategoryType='Type']/Keywords/Item[Keyword='2001203073']" Path="/Values/ItemSearchConfig/SearchCategories/Residents/SubCategories/Item[SubCategoryType='Type']/Keywords">
  <Item>
    <Keyword>2001203073</Keyword>
    <Priority>40</Priority>
  </Item>
</ModOp>
```

### The rest

Neither example mod uses these. The shapes are copied from the base game but are **untested**.

Worker shortage news. WorkforceNewsTracker (140989) pairs a workforce with a newspaper article. WorkforceSliderNewsTracker (141002) does the same for bad or good working conditions. `1999000001` is your workforce and `1999000002` your article.

```xml
<ModOp Type="add" GUID="140989" Path="/Values/WorkforceNewsTracker/WorkforceArticles">
  <Item>
    <Product>1999000001</Product>
    <Article>1999000002</Article>
  </Item>
</ModOp>
<ModOp Type="add" GUID="141002" Path="/Values/WorkforceSliderNewsTracker/WorkforceSliderArticles">
  <Item>
    <TrackingTime>300000</TrackingTime>
    <Min>0.25</Min>
    <Max>1</Max>
    <Article>1999000002</Article>
    <Context>1999000001</Context>
  </Item>
</ModOp>
```

Mail on trade routes. TradeRouteBalancing (140011) turns Local Mail (535) into InterSession Mail (2524) when it leaves a map. `1999000000` is your session.

```xml
<ModOp Type="add" GUID="140011" Path="/Values/TradeRouteFeature/TransportationTypes/Mail/RouteAlchemy/SessionSwitch">
  <Item>
    <LeavingSession>1999000000</LeavingSession>
    <LoadedGood>535</LoadedGood>
    <UpgradedGood>2524</UpgradedGood>
  </Item>
</ModOp>
```

Tourists' needs. Tourists (601379) can ask for your goods.

```xml
<ModOp Type="add" GUID="601379" Path="/Values/PopulationLevel7/PopulationInputs">
  <Item>
    <Product>1999000100</Product>
    <SupplyWeight>25</SupplyWeight>
    <MoneyValue>45</MoneyValue>
    <FullWeightPopulationCount>50</FullWeightPopulationCount>
    <NoWeightPopulationCount>49</NoWeightPopulationCount>
  </Item>
</ModOp>
```

Resident talk. CharacterInteractionBalancing (141703) matches the talking figures in the corner to population levels. To give your residents their own talk you would have to add to its `MapParticipantArchetypeToPopulationLevel` block.

Treasure maps. A treasure map is an item that starts a quest on one map, named by `<TreasureSessionOrRegion>`. Copy one such as Ancient Trade Route Map (New World) (112936) and point it at your session.

More optional blocks, such as garden bonuses, visiting specialists and attractiveness, are on [Extras](extras.md).
