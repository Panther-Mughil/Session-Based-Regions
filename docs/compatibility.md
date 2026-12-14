# Scanner scope and limits

The menu-only scanner uses frozen scan inputs to write the shipped build-mode master lists. It is separate from scanning every installed mod. A master list captures the menu graph visible to the scan that produced it; later mod updates can add or move entries.

Only construction categories and leaves in build mode are candidates for hiding. Ornaments are never hidden. The Streets tab and Settings-Building (1500005200) are kept visible. Mod2 and Mod3 are mod-defined menu keys and may change when their source mods change.

Review `menu_scanner_out/master/summary.md` for unnamed entries, missing templates, and counts. Refreshing the lists requires the scanner inputs; this repository does not run a full scan of the installed mod library as part of its test suite.
