# Your map

SBR does not make a map. This page shows the parts you bring. The examples are cut from the map Marudia in Land of Harvests; Zinjira in The Clove Monsoon is built the same way. Copy the complete block from the base game first, then change it. Never write an asset from memory.

You find the base game's assets by unpacking its `assets.xml` (the file with all game data).

| Part | Marudia | Zinjira | Copied from |
|---|---|---|---|
| Session (the map you travel to) | 2001202000 | 2001203300 | South America session (180025) |
| Region card | 2001202006 | 2001203301 | Region South America (5000001) |
| Small trading post | 2001202007 | 2001203302 | `kontor_main_colony01_01` (101290) |
| Map template | 2001202002 | 2001203308 | any `MapTemplate`, placed next to `moderate_c_01` (110933) |

All of these need your own numbers. Put your ModOps in `data/config/export/main/asset/assets.xml`.

## Session

The session is the map itself. It points to your region card and your map template.

```xml
<ModOps>
  <ModOp Type="addNextSibling" GUID="180025">
    <Asset>
      <Template>SessionSouthAmerica</Template>
      <Values>
        <Standard>
          <!-- Marudia -->
          <GUID>2001202000</GUID>
          <Name>Marudia</Name>
          <IconFilename>data/ui/2kimages/main/icons/icon_session_marudia.png</IconFilename>
        </Standard>
        <Session>
          <!-- Marudia region card -->
          <Region>2001202006</Region>
          <!-- Marudia map template -->
          <MapTemplate>2001202002</MapTemplate>
          <CameraLoopSequence1>11</CameraLoopSequence1>
          <CameraLoopSequence2>10</CameraLoopSequence2>
          <AllowAdvancedCameraSettings>1</AllowAdvancedCameraSettings>
          <TransferData>
            <Item>
              <!-- Old World, and the travel time to it in milliseconds -->
              <Session>180023</Session>
              <Duration>240000</Duration>
              <Direction>NorthWest</Direction>
            </Item>
            <!-- one Item for every other map a ship can come from -->
          </TransferData>
          <SpawnStartShipAndKontor>0</SpawnStartShipAndKontor>
          <SecondPartiesMaySettleHere>0</SecondPartiesMaySettleHere>
          <!-- a picture asset of your own -->
          <WorldMapCardBackground>2001202005</WorldMapCardBackground>
          <WorldMapAsset>data/graphics/ui/3d_objects/world_map/clickable_south_america_01.cfg</WorldMapAsset>
          <MapTemplateForMultiplayer>2001202002</MapTemplateForMultiplayer>
        </Session>
        <Text>
          <LocaText>
            <English>
              <Text>Marudia</Text>
              <Status>Exported</Status>
            </English>
          </LocaText>
        </Text>
        <Locked>
          <DefaultLockedState>1</DefaultLockedState>
        </Locked>
        <WorldMapSound />
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

`<DefaultLockedState>1</DefaultLockedState>` hides the map until a trigger or an expedition opens it.

The session also needs to be added to several base-game lists, or it won't show up: see [Base-game lists](lists.md).

### Opening the map

Land of Harvests opens Marudia the way the base game opens Enbesa: an `ExpeditionSlot` next to Africa_Unlock (803423), an `Expedition` with `<ExpeditionTargetSession>` set to your session, and a trigger that unlocks the expedition. A second trigger unlocks the session directly in creative mode. The [trigger examples](population.md#triggers) show the shape.

## Region card

The **region card** is the entry that describes your map's region to the game. Each Enclave needs its own, even though they all use the Mod1 slot. Copy the whole of Region South America (5000001), then change the lines below. Keep all its other lines.

```xml
<Region>
  <!-- the shared slot; always Mod1 -->
  <RegionID>Mod1</RegionID>
  <!-- Enclave Dirt Road -->
  <Street>2001229801</Street>
  <!-- your own small trading post -->
  <DistributionCenter>2001202007</DistributionCenter>
  <SlotBuildings>
    <Clay>
      <!-- your own clay pit -->
      <Building>2001202145</Building>
    </Clay>
  </SlotBuildings>
  <ConstructionMaterialList>
    <Item>
      <!-- timber -->
      <Asset>1010196</Asset>
    </Item>
    <Item>
      <!-- bricks -->
      <Asset>1010205</Asset>
    </Item>
  </ConstructionMaterialList>
  <!-- Quay System Base and Quay System Base Invisible -->
  <QuayGroundDecal>100446</QuayGroundDecal>
  <QuayInvisibleGroundDecal>101008</QuayInvisibleGroundDecal>
  <CoastGUIDReplacements>
    <!-- Enclave Dirt Road becomes Enclave Quay Street -->
    <Item><OldGUID>2001229801</OldGUID><NewGUID>2001229804</NewGUID></Item>
    <!-- Enclave Paved Street becomes Enclave Quay Street -->
    <Item><OldGUID>2001229802</OldGUID><NewGUID>2001229804</NewGUID></Item>
    <!-- Enclave Snow Road becomes Enclave Snow Quay Street -->
    <Item><OldGUID>2001229807</OldGUID><NewGUID>2001229808</NewGUID></Item>
    <!-- rail crossings become Crossing Rails-Quay -->
    <Item><OldGUID>1010165</OldGUID><NewGUID>80138</NewGUID></Item>
    <Item><OldGUID>1010183</OldGUID><NewGUID>80138</NewGUID></Item>
  </CoastGUIDReplacements>
  <!-- your first residence -->
  <Residence>2001202104</Residence>
</Region>
```

The card also holds the list of town names, the allowed fertilities and the trees. Change those to suit your map.

What belongs to your card, tested with two Enclaves at once: the trading post, the building material bar, the clay pit, extra workers, quay streets, the commuter pier and the newspaper. Island names come from the map. The right-click wheel and the quick bar row are shared by the Mod1 slot.

Clay goes on the base game's Clay Deposit (101061), which works on an Enclave without any change. You only make your own clay pit, tag it Mod1 and list it under `<SlotBuildings>`. Other mine buildings go in the same block.

## Trading post

Copy all the base game's trading posts: small, medium and large (101290 to 101292), and the imperial ones (101293 to 101295). Give each your own number and set:

```xml
<ModOp Type="addNextSibling" GUID="101290">
  <Asset>
    <!-- kontor_main_01 -->
    <BaseAssetGUID>1010517</BaseAssetGUID>
    <Values>
      <Standard>
        <GUID>2001202007</GUID>
        <Name>kontor_main_colony01_01_marudia</Name>
      </Standard>
      <Building>
        <AssociatedRegions>Mod1</AssociatedRegions>
      </Building>
    </Values>
  </Asset>
</ModOp>
```

This shows only the changed lines; copy the whole block. In the copies, also point the upgrade (`Upgradable`, `NextGUID`) at your next trading post, change its costs, and list your workforces under `Distribution`. Then set `<DistributionCenter>` on the region card to your small one.

The base game's influence bonus for expansion lists only its own trading posts in `all colony kontors` (191298). To give yours a bonus, Land of Harvests makes its own list and its own three bonuses next to 191299, 191300 and 191303, and adds them to the InfluenceFeature (140797). Without that, your posts have no bonus.

Upgrading a trading post is unlocked with ordinary triggers. Land of Harvests also makes its own upgrade pools next to asset pools 130104 and 130105.

## Map template and islands

The map template tells the game which map file to load.

```xml
<ModOp Type="add" Path="//Assets[Asset/Values/Standard/GUID='110933']">
  <Asset>
    <Template>MapTemplate</Template>
    <Values>
      <Standard>
        <GUID>2001202002</GUID>
        <Name>Marudia</Name>
      </Standard>
      <MapTemplate>
        <IslandSize>Small;Medium;Large</IslandSize>
        <TemplateFilename>data/sessions/maps/marudia/marudia.a7t</TemplateFilename>
        <TemplateSize>Large</TemplateSize>
        <TemplateRegion>Mod1</TemplateRegion>
      </MapTemplate>
    </Values>
  </Asset>
</ModOp>
```

The map itself is three files: `.a7t`, `.a7te` and `.a7tinfo`. Make them with the community [Anno Map Editor](https://github.com/anno-mods/AnnoMapEditor), where you place your islands. The islands are `.a7m` files; you can copy some into your own mod folders and use those.

Keep island positions on multiples of 8. Islands placed off that grid appear to be drawn without ground; we have seen signs of this but not proved it.

### Island names

Without names, islands show the base game's "Unsettled Island" text. To name one, add an `Island` asset whose `NameOfIsland` is exactly the island's label in your map, a text asset with the name, and a trigger on your session that uses `ActionSetIslandName`:

```xml
<ModOps>
  <!-- next to Campaign_PlayerStartIsland (160002) -->
  <ModOp Type="addNextSibling" GUID="160002">
    <Asset>
      <Template>Island</Template>
      <Values>
        <Standard>
          <GUID>2001202314</GUID>
          <Name>Island_MADRAS</Name>
        </Standard>
        <Island>
          <NameOfIsland>moderate_10</NameOfIsland>
        </Island>
      </Values>
    </Asset>
  </ModOp>
</ModOps>
```

Inside the trigger:

```xml
<TriggerAction>
  <Template>ActionSetIslandName</Template>
  <Values>
    <Action />
    <ActionSetIslandName>
      <!-- your session -->
      <SessionIsland>2001202000</SessionIsland>
      <!-- your Island asset -->
      <IslandAsset>2001202314</IslandAsset>
      <!-- your text asset with the name -->
      <NewIslandName>2001202315</NewIslandName>
    </ActionSetIslandName>
  </Values>
</TriggerAction>
```

## Texts

A **text** is what the player reads. Buildings and most other things need their text in `data/config/gui/texts_english.xml`, under the same number as the asset. Goods can also carry their text inside the asset.

```xml
<ModOps>
  <ModOp Type="add" Path="/TextExport/Texts">
    <Text>
      <GUID>2001202000</GUID>
      <Text>Marudia</Text>
    </Text>
    <Text>
      <GUID>2001202001</GUID>
      <Text>Enter "Marudia"</Text>
    </Text>
  </ModOp>
</ModOps>
```

The game has eleven languages, one file each: chinese, english, french, german, italian, japanese, korean, polish, russian, spanish and taiwanese. Put your text in all eleven; where you have no translation, use the English.

Next: [People and buildings](population.md).
