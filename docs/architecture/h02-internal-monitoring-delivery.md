# H02 — Internal service observation delivery

[ADR-008](../adr/ADR-008-service-observation-contract.md) remains authoritative.
Split H02 into five independently testable increments; these are milestones,
not additional formal roadmap packages. Keep B03 host-loopback observations
unchanged throughout.

| Milestone | State | Deliverable and acceptance boundary |
| --- | --- | --- |
| H02.1 | Implemented; fixture validation | Scoped snapshot codec, sequence recovery, atomic writer, host reader and normalized projection. Test actual filesystem I/O and deterministic clock/failure cases without Docker. |
| H02.2 | Next | Fixed OPA internal HTTP adapter, bounded non-overlapping sampler, dedicated Compose collector/network and output mount. Validate pinned OPA response and real outage/recovery on Docker; no published internal port. |
| H02.3 | Planned; live qualification depends on D01 | Native SPIRE server and agent HTTP readiness, without sharing either socket; validate pre-enrollment, enrollment and dependency failure on pinned SPIRE. |
| H02.4 | Planned | Trusted deployment registration and inventory, generation lifecycle, serialized refresh, versioned read-only API, dashboard/topology freshness and coverage. Keep configured intent, deployment, availability and effectiveness distinct. |
| H02.5 | Planned | Cross-project isolation, collector interruption, recreation, stale/recovery, mounting/network inspection and Linux/Docker Desktop acceptance; close H02 only when demonstrated. |

## H02.1 implementation boundary

[service_observation.py](../../dashboard/backend/service_observation.py) is a
standard-library-only shared contract. The trusted lifecycle supplies the
canonical existing absolute output directory, exact scope and generation,
enabled/disabled intent and verified primary adapter IDs. The scope's writer
may submit only one observation per configured adapter per snapshot. All seven
current ADR-008 IDs are recognized; no network targets, credentials, raw
response bodies, Docker deployment states or control assertion claims enter the
wire contract. The fixture registration of OPA is not a claim that the live
adapter exists.

The sole final file is `observation.json`; UTF-8 JSON, schema version 1, maximum
64 KiB, sequence 1 through 2^53-1, and exactly one internal_http sample for
each adapter. Capture times are explicit UTC, checked against a five-second
future ceiling. Fixed states/reasons, duration 0–3000 ms and bounded HTTP
status are validated, including rejection of duplicate JSON keys, unknown
fields, incorrect types and arbitrary service IDs. Successful response requires
HTTP 200; timeout and connection failure have no HTTP status; a recognized
non-ready outcome has an observed non-200 status. Invalid response is unknown.

A new writer requires an empty final-file slot; a resumed writer must recover
the last valid snapshot for the same registration. The lifecycle must allocate
a fresh generation/directory if recovery fails. Each publish advances sequence
and strictly advances each capture time; equal or regressing times cannot
refresh an observation. The previous on-disk record must match the writer's
last accepted record. A temporary sibling is flushed/fsynced and atomically
replaced; interruption before replacement preserves the preceding record.
Temporary files are removed on handled failure. Process termination can leave
a temporary sibling, which the reader ignores; lifecycle cleanup and mount
qualification remain H02.2/H02.5. No interprocess lock is claimed: the
supervisor must enforce one writer per scope and serialize reader refresh.

The reader rejects linked/reparse-point directory components, linked/nonregular
or oversized final files, and changed file identity/size during bounded read.
A missing/rejected snapshot does not advance a previously accepted observation;
it is retained at its original capture time until stale. Replays, conflicting
same-sequence records and out-of-generation observations cannot update cache.
Duplicate identical rereads never extend freshness. A new accepted sample has
at most 30 seconds remaining, bounded by capture age and elapsed host time;
once stale it stays stale until a strictly newer valid snapshot. Freshness is
in-process; a host restart reconstructs it from original capture time. This
does not provide durable monotonic clock state across host restarts.

Projection includes intent and adapter coverage from registration, unknown
deployment, and control effectiveness always not_assessed. Disabled services
remain disabled regardless of reachability. Pending or missing sample is
unknown; stale includes original state and check time. This is a filesystem
contract, not yet a collector service, API, dashboard update or live OPA/SPIRE
observation. Trusted directory ownership and a dedicated writable mount are
essential; the reader does not defend against a privileged host attacker
replacing the directory hierarchy during a read or a compromised collector
misrepresenting its own observations.

## Validation

Run from the repository root with supported Python 3.13 or 3.14:

```bash
python -m unittest dashboard.backend.test_service_observation -v
```

The targeted tests exercise real temporary files, rejection, scope separation,
atomic update failure, restart/replay, and stale behavior. Symlink cases can
skip when the OS disallows symlink creation. Docker and Desktop validation,
live network segmentation and adapter-specific response criteria are tracked
in the [validation backlog](../validation-todo.md).
