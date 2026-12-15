# Shared preserving scalar writer

Follow-up to the measured settings table. One implementation consumes all
26 rows; it does not dispatch to seven copied family writers. The older
component PRs remain evidence, not required duplicate implementations.

SettingsWriter is not registered in the application. It advertises no generic
write, Store, topology or controller capabilities. There is no model-selector
display query, automatic bypass, scene recall or mode change. Only table rows
and explicitly measured dependency displays can be queried through its final
output boundary. Default read-only output is unchanged.

Each review pins the current preset and complete fresh observed state. The
same connection owns a single expiring review. A SET permit is bound to the
exact bytes, thread and expiry, consumed before transport, and checked again
at the send boundary. The independent display and raw bulk word must agree;
all other observed words, routing, names, modifiers, channel and bypass must
remain unchanged. Any uncertain SET latches the connection, with no retry,
fallback or automatic restoration. Explicit restoration is a separate review.

The original model/channel/bypass/dependency conditions, zero encodings,
display scales, tolerances and Amp one-unit delta remain table-driven.
Muted external monitoring remains required for component qualification.
Changing monitoring policy or allowing active effects needs explicit evidence,
not an accidental broadening during refactoring.

## Acceptance status

Synthetic port traffic exercises all 26 settings, signed zeros, dependencies,
stale/foreign/expired reviews, no-ops, full preservation and uncertainty.
These are software tests. Existing family hardware evidence does not qualify
this refactored adapter automatically. The new clean writer subsequently
passed a separate native MK2 regression on 10 December: all26 controls changed
and explicitly restored, with full-state and independent Axe-Edit comparisons.
The consuming pilot also passed a real-provider browser trial. Exact sources,
conditions, restoration and limits are in
[the dated hardware record](AFX3-SETTINGS-HARDWARE-20261210.md).
No physical MK1 or audible acceptance is claimed. No preset is stored by this
component, and the normal installation is not activated by this draft.
