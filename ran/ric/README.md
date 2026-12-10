# Near-RT RIC

[Chapter 10](../../book/10-oran-near-rt-ric-and-e2.md) covers the pinned FlexRIC
controller, the service-model libraries and monitor xApps, the OAI E2 agent,
and the isolated uplink-scheduling exercise.

The public controller build uses `patches/` and `cluster/`. The gNB's
embedded agent uses the separate patches under `../oai/patches/`. Appendix A
shows which patches belong to each source tree and checks their application
before any build.
