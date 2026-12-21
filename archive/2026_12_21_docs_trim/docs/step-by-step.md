# Create an Enclave

An **Enclave** is a custom session inside a host region. It keeps its own buildings and unlock progression while SBR hides the host's build menu during that session.

## Before you start

You need a custom session asset and its GUID, a host key from [regions.md](regions.md), and a GUID band owned by your mod for the Enclave's categories, buildings and products. You do not need a trigger GUID: SBR owns the one timer trigger.

## Steps

1. Build your session, region and buildings as normal Anno assets in your own mod, with GUIDs from your own band.
2. Write the Enclave file (format 1), see [enclave_file.md](enclave_file.md). List each tab, menu entry and other item with its unlock rule.
3. Make your mod depend on `session_based_regions`.
4. Test on a fresh save: enter the Enclave, leave it, and enter again. Check that your menu appears inside and the host menu is back outside.

The pre-built generator can check an Enclave file offline from `Source/` (`python3 -I generate.py --dry-run`). Generator output is not proof of in-game behaviour.
