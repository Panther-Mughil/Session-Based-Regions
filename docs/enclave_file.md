> Format 1 is the pre-built generator format kept in `Source/configs/`. The runtime redesign reads an Enclave file from the Enclave mod's own folder instead; the format-1 shape is recommended there but still awaiting the owner's confirmation.

# Writing an Enclave file

An **Enclave** is a custom region that SBR creates inside a host region, such as
Marudia inside the New World. An **Enclave file** tells SBR what belongs to that
Enclave and when each thing unlocks. It is one JSON object, in format 1.

Put the file at `Source/configs/enclaves/<mod_id>.json`. The file name must equal
`mod_id`, for example `land_of_harvests.json`. Use underscores in `mod_id`, never
dashes or spaces.

A **GUID** is the number that names one game asset. Write it as a whole number.

## Fields

| Field | Required | What it means |
|---|---|---|
| `format_version` | yes | The number `1`. Old format 0 files are refused. |
| `mod_id` | yes | Your mod's ModID, in lowercase with underscores. Must equal the file name. |
| `mod_name` | no | Your mod's name as players read it. Used in messages only. |
| `name` | yes | The Enclave's name, for example `Marudia`. |
| `session` | yes | The GUID of the session asset, for example Marudia session (2001202000). |
| `host` | yes | The host region's plain name: `old_world`, `new_world`, `enbesa`, `arctic`, `new_horizons_asia` or `return_to_the_orient`. |
| `tiers` | no | Your population levels, as `"name": GUID`. Needed if any row uses a tier-and-count rule. |
| `tabs` | yes | Your own construction tabs. One row per tab. May be an empty list. |
| `menu` | yes | Your entries in the build menu: buildings and chains. One row each. May be an empty list. |
| `other` | no | Everything else SBR must lock outside and unlock inside: workers, fields, modules, storage lists, products, shared products. |
| `keep_visible` | no | Host menu entries that stay unlocked inside this Enclave. A list of GUIDs. |
| `about` | no | One or two sentences for readers. Never read by code. |

Tier names must use underscores, with no dashes or spaces. A tier's GUID, the
`session` GUID, every row GUID and every `keep_visible` GUID must be a whole
number of 7 to 10 digits and must not sit in SBR's own block
`2001229960`-`2001229999`.

One GUID may appear only once in the file, in any section. A duplicate is
refused.

## The three sections

A row has the same shape in `tabs`, `menu` and `other`:

```json
{ "guid": 2001202160, "name": "Koozh chain", "unlock": { "tier": "uzhavar", "count": 50 } }
```

- `guid` is required: the asset's number.
- `name` is optional: a label for people reading the file. SBR never uses it.
- `unlock` is required: one rule, from the list below. A row with no rule is
  refused, so a forgotten rule cannot silently unlock on arrival.
- `trigger` is optional and allowed only when `unlock` is `"own_trigger"`. It
  takes a GUID. The loader checks it as a GUID but does not write it into the
  emitted Lua.

The section says what kind of thing the GUID is. SBR must know which GUIDs are
tabs, which are build-menu entries and which are neither:

- `tabs`: your own construction-menu tabs. SBR owns these menu tabs.
- `menu`: your entries in the build menu, such as buildings and chains.
- `other`: background content that is not a menu entry of its own.

The rule and the section are separate. A `start` helper can sit in `other`, and
a population-gated farm can sit in `other` too.

## The five unlock rules

| Rule in the file | What it means |
|---|---|
| `"start"` | The player has it the moment they arrive. It is part of the starting menu. |
| `"entry"` | SBR unlocks it on arrival too, but it is background content: workers, fields, modules, helper assets. |
| `{ "tier": "<name>", "count": <number> }` | Your own trigger unlocks it at that population. The tier name must be in `tiers`, and the count must be a positive whole number. SBR keeps a catch-up copy for a player who earned it earlier. |
| `"tier_good"` | A product. SBR never unlocks it and never catches it up; the tier's own goods list does. It stays in the Enclave's content, so SBR relocks it outside and another Enclave in the host hides it. |
| `"own_trigger"` | A thing unlocked by your own trigger with no population count, such as a quest. SBR never unlocks it or catches it up, relocks it outside, and the ledger restores it. |

`start` and `entry` unlock at the same moment. They are kept apart because SBR's
runtime has two lists for them. `tier_good` and `own_trigger` behave the same at
runtime today: both wait for something other than SBR to unlock them.

## What the checker refuses

The checker stops the build and names the file, field and fix when it finds:

- a missing or wrong `format_version`;
- a file name that does not equal `mod_id`, or a `mod_id` with a dash or space;
- an unknown field, or an unknown field inside a row;
- a `host` that no region file declares;
- a GUID outside 7 to 10 digits, or inside `2001229960`-`2001229999`;
- the same GUID twice in one file;
- a row with no `unlock`, or an unknown unlock word;
- a population rule whose tier is not in `tiers`, or whose count is not a
  positive whole number;
- a `trigger` field on a row whose unlock is not `"own_trigger"`;
- a `tabs` or `menu` key left out.

Rules the old lists enforced by hand now hold by construction, because every
GUID has exactly one line and one rule.

## Worked example: Marudia

This is a short excerpt of the real file
`Source/configs/enclaves/land_of_harvests.json`. It shows the three sections and
four of the rules. The real file also has many more rows.

```json
{
  "format_version": 1,
  "mod_id": "land_of_harvests",
  "mod_name": "Land of Harvests",
  "name": "Marudia",
  "session": 2001202000,
  "host": "new_world",
  "tiers": {
    "uzhavar": 2001202021,
    "vanigar": 2001202031
  },
  "tabs": [
    { "guid": 2001202150, "name": "Uzhavar", "unlock": "start" },
    { "guid": 2001202151, "name": "Vanigar", "unlock": { "tier": "vanigar", "count": 1 } }
  ],
  "menu": [
    { "guid": 2001202104, "name": "Uzhavar Residence", "unlock": "start" },
    { "guid": 2001202160, "name": "Koozh chain", "unlock": { "tier": "uzhavar", "count": 50 } }
  ],
  "other": [
    { "guid": 2001202027, "name": "Uzhavar Workforce", "unlock": "entry" },
    { "guid": 2001202180, "name": "Sesame_Farm", "unlock": { "tier": "uzhavar", "count": 200 } },
    { "guid": 2001202060, "name": "Koozh", "unlock": "tier_good" }
  ]
}
```

The Uzhavar tab (2001202150) is part of the starting menu. The Vanigar tab
(2001202151) opens at 1 Vanigar. The workforce (2001202027) is background
content unlocked on arrival. The Sesame Farm (2001202180) unlocks at 200
Uzhavar through the mod's own trigger. Koozh (2001202060) is a product, left to
the Uzhavar goods list.

## Converting an old file (v0 to format 1)

The loader refuses an old format 0 file with one line naming the converter. Run
it from `Source/`:

```bash
python3 -I tools/convert_enclave_v0_to_v1.py \
    --names names.json --out configs/enclaves_v1 configs/enclaves/*.json
```

- `configs/enclaves/*.json` are the old files to convert (or pass a folder).
- `--names` is optional: a JSON map of GUID to asset name.
- `--registry` is optional: the registry file used for `global_keep_unlocked`.
- `--out` sets the output folder. Without it the files go to a sibling
  `enclaves_v1/` folder, so the input files are left alone.

The converter refuses a file whose old lists cannot be expressed with the five
rules. Move the converted files into `configs/enclaves/` yourself after you
review them.
