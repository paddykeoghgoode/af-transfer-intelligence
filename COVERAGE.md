# Coverage and development roadmap

Baseline measured from main on 24 December 2026. These figures are a dated snapshot, not live counters.

| Metric | Baseline | Source |
|---|---:|---|
| Registry candidates | 5,769 | player-registry.json |
| Verified identities | 4,325 | identity_status = verified |
| Remaining candidates | 1,444 | total minus verified |
| Cached Wikidata identities | 3,795 | wikidata-identities.json |
| Identified image filenames | 977 | image_filename present |
| Photo licence metadata | 10 | photo present |

Verified identity does not guarantee current membership or report-level identity. Remaining candidates may include nonplayers and ambiguous names. Photo metadata is not proof of a downloaded image; inspect the [published index](https://paddykeoghgoode.github.io/af-transfer-intelligence/player-photos/index.json) and deployment logs.

## Outstanding work

- [ ] Generate fresh coverage counts automatically after successful collection and verification; publish timestamp and denominators.
- [ ] Report configured squads, populated squads, stale squads and missing leagues; expand coverage and daily refresh.
- [ ] Resolve remaining candidate identities, quarantine ambiguous/nonplayer records, validate report-level identity.
- [ ] Verify current club and position, support loan club and parent club separately, track membership freshness.
- [ ] Increase licence metadata throughput and downloaded photo coverage; monitor failures, preserve attribution.
- [ ] Track RSS configured/reachable/failing feeds and report coverage by club, publisher and language.
- [ ] Validate cross-repository snapshot consumption and live profile routes, photos, crests and mobile layout.
- [ ] Confirm Club Hubs 1.1.0 release ZIP and production installation.
- [ ] Enable profile indexing only after canonical routes and identity validation pass.

## Sources and related work

- [Registry](player-registry.json)
- [Identity cache](wikidata-identities.json)
- [Squad cache](wiki-roster.json)
- [Collection runs](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/collect.yml)
- [Verification runs](https://github.com/paddykeoghgoode/af-transfer-intelligence/actions/workflows/verify-players.yml)
- [Club Hubs roadmap](https://github.com/paddykeoghgoode/FPL-plugins/issues/45)
- [Processing engine roadmap](https://github.com/paddykeoghgoode/af-processing-engine/issues/37)

Do not mark a production feature complete solely because a PR is merged or a workflow is green.
