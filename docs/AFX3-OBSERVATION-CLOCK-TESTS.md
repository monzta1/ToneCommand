# Immediate fake-port observation time

This changes tests only, not request timeouts, preservation, permits, review
expiry, MIDI settle/retry behavior, production clocks or hardware admission.

The III scalar/transition/model/staged AI fixtures supply reply bytes synchronously.
Under a loaded Windows runner, a worker can nevertheless be descheduled after
queuing that reply and before parsing it. The real 0.6-second request deadline
then correctly refuses the stale observation. A test intended to exercise a
mapping or complete scene preservation can instead stop at synthetic identity.

Retained stress results:

- Local integration `ac8472e0a3cac93f109fac0f4563349e6f38c417`:10079 passed,
  20 skipped, one positive bypass API case returned uncertain/409 rather than
  claiming an unverified transition. No hardware ports or provider were used.
- Context candidate `b40a3152112cd8e70580e98f4c3953c45a11149f`:5370 passed,
  18 skipped, one mapping-negative test stopped at an incomplete fresh identity
  rather than reaching its intended model/Level refusal. The inherited local
  Windows symlink-privilege fixture was explicitly deselected in that run.
- The first clock-support head `db3fba6a064dce3d8ae4f4010d9ec6bc56ce818d`
  passed 312 focused checks, but its full run passed 5360 with 18 skipped and
  stopped one staged-model validation case at the same missing synthetic
  identity. Its report is retained. The same explicit clock is therefore
  requested by all four immediate-port AI caller fixtures, not just two.

The injected immediate-port fixtures now explicitly request a module-local
reader clock that advances by packet-observation work. They do not replace
stdlib time or writer/review clocks and do not cache replies. The complete
traffic, typed action, scene-map and preservation assertions are unchanged.

Dedicated checks prove that real time stays separate, an immediate identity
retains its literal bytes, a missing reply still expires at its requested
bound, and even an already queued valid reply is refused after the deadline.
The separate real deadline, excessive traffic and malformed-response suites
remain in the focused gate run. This does not relax a production watchdog or
qualify a new hardware function.
