# FNDRIVE drive-session server (Phase 1, host side)

Implements the signed wire contract (`../WIRE-CONTRACT-DRAFT.md`,
candidate 2): the DOS redirector connects to this server on TCP,
authenticates with an RC8-style role profile, switches to binary
framing after `DRIVE 1`, and issues D* file verbs against the
configured workspaces. Policy (role ceiling, workspace mode, alias
grants, path confinement, 8.3 hiding) is enforced here, server-side.

Run it:

```
python drive_server.py --config workspaces.json
```

Copy `workspaces.example.json` and adjust: `allow` lists the source
addresses permitted to reach AUTH at all, `profiles` maps each role
to a file holding that role's 32-hex credential (the same shape as
the RC8 profile folders; key material is never logged), and each
workspace names its host folder, its `read`/`write` mode, and the
roles explicitly granted the alias. Effective write permission is
the publisher role ceiling intersected with the workspace mode,
recomputed on every mutation.

Tests (from the repo root):

```
python -m unittest discover -s tests -v
```

## OEM filenames

DRIVE 1 selects CP437 or CP850 per connection. Paths and DFIND names
use that encoding with a little-endian 16-bit byte count. Workspace
aliases and session lines stay ASCII. A host component must fit 8.3
and be representable in the selected page. Unrepresentable names and
ambiguous case matches are hidden and counted at attach.

Case comparison uses the Unicode uppercase mapping only when the
result fits one byte in the negotiated page. Otherwise the original
byte is preserved. For example, sharp s remains distinct from SS.
This deterministic rule has been tested on the host. Comparison
against the active FreeDOS country tables remains a guest check.
