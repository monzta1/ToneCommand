# Active Amp model preparation

Separate component, not app activation. Reuses the shared scalar/scene/model
owner. Model destinations remain Bassguy 0 and Brit 800 14. Qualified source
models additionally include Double Verb Vibrato 4. Exact MK2/33.02 only.

An active current Amp 1/A can be explicitly bypassed during confirmed SEND
before loading the new model. Already quiet Level (-60 through -12 dB) and
no Amp modifier are required. No level staging or automatic engage. Bypass
is not audio mute and may pass dry signal; external monitoring must be muted.

Review only reads and explicitly names both shared A voicing replacement and
current-scene Amp bypass. Strict separate reset acknowledgement is required.
An already matching model is a complete no-op, preserving its active/bypassed
state without verification recalls. Other scene assignments, channels, levels,
modifiers, routing and opaque words must survive. Unknown outcomes latch,
without SET retry, automatic rollback, Store or NAM.

The legacy model owner remains already-bypassed-only; its output permissions
are unchanged. The new stage permit only admits one exact Amp bypass-ON frame
on the owning thread before expiry. It cannot overlap scalar/model/scene
permits or engage the amp. A complete current-state comparison verifies the
stage before the inherited model writer is allowed to proceed.

Independent native/editor and consuming AI acceptance remain source-specific.
Only software tests are not hardware permission. This component does not
qualify louder starting levels, other models/instances/channels, MK1, audible
results or a physical limiter. NAM stays last.
