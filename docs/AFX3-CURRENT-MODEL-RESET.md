# Amp model reset on the current-sound owner

This component inherits the shared scalar and scene/bypass implementation.
There is no app registration, new screen, model picker, planner permission or
automatic deployment. Ordinary users still need the separate consuming slice.

Only the measured Amp1/A models 0 (59 Bassguy Bright) and 14 (Brit 800 2204
High), exact MK2/33.02 identity, are admitted. The 336-name catalog is metadata,
not permission to load every model. The amp must already be bypassed and at an
independently verified -60 through -12 dB level, without any Amp modifier.
No implicit level/bypass staging writes or re-engage happen.

Review only reads. It explicitly declares replacement of the full 142-word
Amp A voicing region, shared by other scenes using A. Confirmed SEND requires
external mute and separate acknowledgement of this reset. Complete current
state is rechecked. Before/after eight-scene maps must agree; the original
scene is returned exactly. Recalls are mutations and occur only during SEND.
All Amp B-D words, other blocks/modifiers, names, routing and opaque words
must be retained. Even within A, Level and stored bypass word stay exact.
The writer never claims that model loading preserves the old A voicing.

The final output permit is exact-frame, owning-thread, expiry-bound and
single-use, with no overlapping scalar/transition permit. Unknown outcomes
latch the same connection. No SET retry, automatic rollback, Store or NAM.
A matching model is a no-op, with no scene surveys or native mutation.

Existing scalar row qualifications remain unchanged; selecting Brit 800 does
not silently qualify its knobs or enable the amp. Physical MK1, other models,
other channels, real-provider/UI consumption and audible acceptance remain
separate. Existing component PR3 is provenance, not acceptance of this new
inheriting runtime. Record fresh native/editor evidence before claiming it.
