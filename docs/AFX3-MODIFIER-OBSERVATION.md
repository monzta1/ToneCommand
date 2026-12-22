# Passive modifier-label observations

This focused read-only component prepares independent controller readback.
It is not a controller writer, planner action or new application screen.
The normal adapter, observation output, scalar writer and default registration
are unchanged. There is no source assignment, allocation, scene recall, Store,
NAM/IR transfer, global setting or firmware/chassis write qualification.

`ModifierReader.observe([1, 2])` obtains a fresh complete observation, reads
three independent device-formatted labels for each explicitly selected modifier
slot, and requires another matching complete observation. Any missing display,
unknown modifier layout or concurrent change refuses the result. Unassigned
records may retain old fields; a label does not prove an active binding.

Only slots1-32 and fields0/10/17 are admitted. Virtual objects3-34 use field0
for Source; this is not an effect model-selector query. The exact14-byte passive
`01 10` form is checked both when constructing requests and at the final output.
Replies retain the existing bounded observation deadlines, traffic/byte limits,
checksum/model validation, fixed display envelope and ASCII/NUL requirements.
The result explicitly grants no hardware write or qualification.

## Evidence status

The mandatory gates plus affected observation/transport suites passed173 cases
on Windows x64/Python3.12. This includes44 observer cases. Synthetic fixtures
test output boundaries, malformed/oversize responses, unknown layouts and
state changes; they are not hardware evidence.

On 11 December2026 the exact component commit
`64aba544fdc17fccfc61740bc9bc18804347345c` was run natively against a real
MK2, exact firmware33.02.20261113, muted test preset329/S1. Three explicit
slots produced nine passive formatted GETs: External1/FAST POS/CHAN A,
External2/OFF/ALL and NONE/OFF/ALL. The last record was unassigned, not a
third active controller. Fresh complete before/after observations matched,
including opaque fields, all bulk words, routing, names and modifier records.
There were zero mutation requests, scene recalls, Store or permissions changes.

The native component source SHA256 was
`8d8b56536f8cf8b43644b11ceb9f85d6e3b0912951a0eaa6fee0a7582f7e2b53`.
The private receipt SHA256 is
`659db9796fcf09006d5e98d45e2786eabaca04a9ca02dc632eb83ef159be08ac`.
Raw user preset/capture files are not included in the repository. The receipt
labels this as read-only component evidence, not controller write qualification.
Native qualification of a consuming controller writer, physical pedal movement
and MK1 hardware remain separate steps. No default capability was enabled.
