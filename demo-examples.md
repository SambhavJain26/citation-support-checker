# Demo examples

All three cases were run through the browser page with live OpenAlex lookups. The first two also used the configured model.

| Sentence | DOI | Verdict | What happened |
| --- | --- | --- | --- |
| LIGO detected gravitational waves from the merger of two black holes. | `10.1103/PhysRevLett.116.061102` | Supported | The abstract reports the detection and the binary black hole merger. The quote passed the guard and was highlighted. |
| GW170817 was produced by the merger of two black holes. | `10.1103/PhysRevLett.119.161101` | Not supported | The abstract describes a binary neutron star inspiral. The guard removed a quote it could not match to the abstract. |
| DNA has a double-helical structure. | `10.1038/171737a0` | Can’t tell | OpenAlex has no abstract for this paper. |
