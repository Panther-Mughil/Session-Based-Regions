# Create an Enclave

An **Enclave** is a custom session inside a host region. It keeps its own buildings and unlock progression while SBR hides the host region's build menu during that session.

## Before you start

You need a custom session asset, its GUID, a host menu key, and a free GUID band owned by your mod. SBR allocates the Enclave's apply trigger from that band. Do not use SBR's reserved machinery range for your own session.

## Use the app

Install the optional GUI dependency and start the app:

```sh
python -m pip install '.[app]'
python -m app.main
```

Choose a host region, enter your mod and session names, session GUID, script prefix, and your unused GUID band. Add category and building GUIDs, content GUIDs, and threshold rows as `item_guid level_guid count`. Every GUID must be a decimal string; each threshold item must also appear in `content_items`.

Choose an output folder. The app writes your session fragment, validates it with the policy generator, and saves `generated/policy.json`. The current public sync does not yet emit the XML/Lua game mod; that follows the final Lua sync.

## Use the Marudia example

Click **Load Marudia example** to populate the form from the public example fragment. Then choose a temporary output folder and run **Validate and generate**. Marudia uses the New World menu key `Colony01`; its host region asset is New World region (`5000001`). This is a reference example: replace its mod identity and GUID band before creating your own Enclave.

## After generation

Review the fragment and the policy report. Confirm the host region, item ownership, hide-set size, and that your trigger band does not overlap another mod's assets. The generated policy is not proof of in-game behavior. Test a fresh save and a round trip through the Enclave after XML/Lua emission is available.
