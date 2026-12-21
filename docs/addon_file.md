> Format 1 is the pre-built generator format kept in `Source/configs/`. The runtime redesign reads an Enclave file from the Enclave mod's own folder instead; the format-1 shape is recommended there but still awaiting the owner's confirmation.

# Writing an add-on file

An **add-on file** lets another mod add content to someone else's Enclave
without editing that Enclave's file. It is one JSON object, in format 1. An
add-on may only add. It cannot change or remove base rows.

The add-on's mod still writes its own game XML and its own unlock triggers, just
as the Enclave's mod does. The add-on file only tells SBR which rows to lock
outside the Enclave and keep as the catch-up copy inside it.

## Where the file lives

Put it at:

```
Source/configs/addons/<enclave_mod_id>/<addon_mod_id>.json
```

The folder name must equal the Enclave file's `mod_id`. The file name must equal
the add-on's own `mod_id`. An add-on that adds to two Enclaves ships two files,
one in each folder.

Example: `Source/configs/addons/land_of_harvests/marudia_s_tier.json`.

A folder whose name matches no Enclave file is an error (`ADDON_ORPHAN`). The
`adds_to` field must equal the folder name.

## Fields

| Field | Required | What it means |
|---|---|---|
| `format_version` | yes | The number `1`. |
| `mod_id` | yes | The add-on mod's own ModID, in lowercase with underscores. Must equal the file name. |
| `mod_name` | no | The add-on mod's name, for messages only. |
| `adds_to` | yes | The `mod_id` of the Enclave this adds to. Must equal the folder name. |
| `tiers` | no | New population levels this add-on brings, as `"name": GUID`. A name that already exists in the base is refused. |
| `tabs` | no | New tabs. Same row shape as the Enclave file. |
| `menu` | no | New menu entries. Same row shape. A row has no tab field; it is just a menu entry you add. |
| `other` | no | New goods, workers, fields and modules. Same row shape. |
| `about` | no | One or two sentences. Never read by code. |

There is no `name`, `session`, `host` or `keep_visible` in an add-on file.
Those belong to the base Enclave. An add-on file that names one is refused with
the words "an add-on may only add".

A row has the same shape as in an Enclave file: `guid`, optional `name`, and one
`unlock` rule. The five rules are the same: `start`, `entry`, a tier and count,
`tier_good` and `own_trigger`. A row's population rule may name a base tier
(for example `uzhavar`) or a tier the add-on itself defines.

## The "add only" rules

- **No way to name a base row.** A field the add-on file does not allow is
  refused. There is no field for editing or removing a base row.
- **A reused GUID stops the build.** The same GUID in the base and an add-on,
  or in two add-ons, is a hard error. The message names both files that claim
  it. This includes a tier GUID and a tier name: an add-on cannot redefine
  `uzhavar`.
- **Tier names must exist.** A tier named in an add-on row must be defined in
  the base or in the same add-on. An unknown tier is refused and the message
  lists the known tiers.
- **Own GUID band.** Every new GUID comes from the add-on mod's own band, as a
  whole number of 7 to 10 digits. A GUID in SBR's block
  `2001229960`-`2001229999` is refused.
- **The host menu stays honest.** An add-on GUID that is already in the host
  region's menu list is refused; an Enclave must not hide its own content.
- **No trigger GUID.** An add-on needs no trigger GUID. SBR's one timer trigger
  runs for every Enclave. A row cannot be claimed by two add-ons because the
  GUID check refuses it first.
- **Merge order does not matter.** Add-ons merge sorted by `mod_id`. Results are
  sets, so the order only changes the order of error messages.
- **Build time.** SBR reads add-on files when SBR itself is built. An add-on
  takes effect in an SBR build that includes its file. There is no consent field
  and no maintainer list; review of the pull request is the only gate.

## Worked example: a fake S Tier add-on for Marudia

**Every GUID below is fake.** They start at `1999000001` so nobody mistakes
them for a real band. Never use them in a real mod. The example file is
`Source/configs/addons/land_of_harvests/fake_marudia_s_tier.json`.

```json
{
  "format_version": 1,
  "mod_id": "fake_marudia_s_tier",
  "mod_name": "FAKE example: Marudia S Tier",
  "adds_to": "land_of_harvests",
  "about": "FAKE EXAMPLE. Every GUID below is made up and must never be used.",
  "tiers": {
    "s_tier": 1999000001
  },
  "tabs": [
    { "guid": 1999000002, "name": "FAKE S Tier tab", "unlock": { "tier": "s_tier", "count": 1 } }
  ],
  "menu": [
    { "guid": 1999000010, "name": "FAKE S Residence", "unlock": { "tier": "s_tier", "count": 1 } },
    { "guid": 1999000011, "name": "FAKE S Market", "unlock": { "tier": "s_tier", "count": 100 } },
    { "guid": 1999000012, "name": "FAKE S Tower", "unlock": { "tier": "s_tier", "count": 300 } },
    { "guid": 1999000013, "name": "FAKE Spice chain", "unlock": { "tier": "uzhavar", "count": 150 } }
  ],
  "other": [
    { "guid": 1999000020, "name": "FAKE S Workforce", "unlock": "entry" },
    { "guid": 1999000021, "name": "FAKE Spice Mill", "unlock": "entry" },
    { "guid": 1999000030, "name": "FAKE Saffron (good)", "unlock": "tier_good" }
  ]
}
```

This adds one new tier (`s_tier`), one new tab that opens at 1 S Tier, four menu
entries (three on the new tier, one chain in an existing tab at Uzhavar 150),
two background rows and one good. The base Marudia file is not touched. Its rows
and the add-on's rows merge into one Enclave, and every row is owned by Marudia
for hiding and locking.
