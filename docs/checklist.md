# Checklist

## Good to know

- **The quick bar.** Only one Enclave has its own quick bar row: the one whose region card has the lowest number. Every other Enclave, starting with your second, shares the Old World's. SBR can't change this.
- **The right-click wheel** is off inside Enclaves.
- **The base game's regions** lose their ready-made quick bar buttons.
- **One building, one Enclave.** Each mod brings its own copy that makes the same good.
- **`never_lock` is for goods** and fertilities, never for buildings or tabs.
- **Creative mode** does not open `never_lock` entries; your own trigger does that if needed.
- **Preview triggers** need a session condition and a repeating reset.
- **Not tested yet:** add-ons, base-game population levels and switches, switches, `open_when_all`, normal games and co-op. In co-op, two players on different maps can change each other's menu.

## Common mistakes

1. **The log doesn't mention your mod.** Check the path `data/sbr/enclave.json`, that the folder has a `modinfo.json`, and that your mod and SBR are both loaded.
2. `bad_json`: look for comments and trailing commas.
3. `old_format` or `old_key`: the file is written for an older SBR. Set `"sbr_enclave_format": 3` and use the new names.
4. `mod_id_mismatch`: `mod_id` must be exactly your `ModID`. It can't be left out.
5. `bad_guid` outside `never_lock`: a mod GUID needs at least seven digits; `never_lock` takes base-game numbers of any length.
6. `tab_not_opened`: add the tab to an opening list.
7. **A building shows up too early:** give it `<Locked />`.
8. **A building can't be placed:** it lacks `<AssociatedRegions>Mod1</AssociatedRegions>`.
9. **No quay, railway, canal or snow road:** open them in `roads`.
10. **Your things show on another map:** a trigger of yours has no session condition.
11. **Something in `never_lock` stays locked in creative:** add it to your creative trigger.
12. **The greyed-out farm with no icon:** if you use a good that already has its own main factory, set `<IsMainFactory>0</IsMainFactory>` on your building.
13. **Something opens too early:** your Enclave file has the preview count, or a number that differs from your trigger. [Keep them the same](population.md#keep-the-numbers-the-same).

All reasons are listed under [Settings](settings.md#why-a-file-is-refused).

## Final checklist

Files

- [ ] SBR 1.0.6 or newer is in your release zip as real files.
- [ ] `ModDependencies` and `LoadAfterIds` both name `session_based_regions`.
- [ ] `data/sbr/enclave.json` is next to your top `modinfo.json`, and `mod_id` matches.

Map ([Your map](map.md))

- [ ] Session, region card (RegionID `Mod1`), trading posts, map template, map files.
- [ ] Texts in all eleven language files.

People ([People and buildings](population.md))

- [ ] Population group, levels, workforce, residences.
- [ ] Your own buildings and services, each tagged `Mod1`.
- [ ] Menu tabs, added to the Mod1 menu and listed in your Enclave file.
- [ ] Unlock and preview triggers, and a creative one if you need it.
- [ ] Every count in `open_at_population` equals the count of the trigger that opens the item.

Lists ([Base-game lists](lists.md))

- [ ] Session list, world map, co-op icons, creative start, shortcut, travel times.
- [ ] Worker order, worker menu, commuter pier, worker value, incidents, needs screen.
- [ ] Goods search, warehouse goods, SBR's goods lists, fertility order, specialist lists.

Test

- [ ] `SBR2_log.txt` shows `enclave_ok` and no `enclave_warn`.
- [ ] Travel to your map and check every tab, building and road.
- [ ] Travel to another Enclave: your things are gone.
