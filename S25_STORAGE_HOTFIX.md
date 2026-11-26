# S25 storage hotfix (patch 39)

## Observed Windows failure
User's S24_S25_VERIFY.cmd log: 58 tests, 11 failure events (including subtests), all in tests.test_mcp_integrity_audit. The same log confirms migration 0004, database/Django/MCP/Ollama/worker READY and S25_SMOKE PASS (two CV steps, three versions, original preserved). Android build was not reached by the failing verification script.

## Changes
- Restore integrity checks in get_metadata: schema, UUID identity, strict integer size, SHA-256 syntax and actual content hash, allowed MIME and actual image format. Existing corrupt record yields IMAGE_CORRUPT, unknown ID yields IMAGE_NOT_FOUND.
- load and image_base64 share the validation; no lossy recompression or changes to the S25 limits (4 MiB transfer, 48 MiB pipeline).
- prune_older_than uses UUID from the metadata filename, never the referenced UUID in JSON; skips corrupt entries instead of deleting another image. Damaged entries may need manual offline inspection; no automatic destructive recovery is attempted.
- Add 8 regression tests in a separate file; preserve existing audit tests on the user's PC. The verification script now runs both suites.

## Local evidence
62 tests run: 61 passed, 1 skipped (FastMCP SDK unavailable). Local source archive + patches 35–38 contain an earlier version of tests.test_mcp_integrity_audit (5 tests instead of the 9 test methods in the Windows log). The new suite independently covers the reported failures, but exact Windows tests must be rerun. Django and Android were not executed here. No migrations or dependency changes are required by this hotfix.

## Installation
Stop Django, MCP and worker (Ctrl+C in their windows) before replacing files. Extract the patch ZIP into C:\Mehmat. Run in CMD:

    cd /d C:\Mehmat\vision
    S24_S25_VERIFY.cmd
    PCVISION_START_ALL.cmd
    S25_SMOKE.cmd

For a focused test from the backend folder:

    cd /d C:\Mehmat\vision\pc_vision_backend
    .venv\Scripts\python.exe -m unittest tests.test_mcp_integrity_audit tests.test_s25_storage_regression -v

Do not overwrite the new hotfix with the older patch 38 afterwards.
