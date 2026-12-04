# Demo examples

All three DOI lookups were run against live OpenAlex. The first two model verdicts are pending a run with an API key.

| Sentence | DOI | Expected verdict | Observed verdict |
| --- | --- | --- | --- |
| LIGO detected gravitational waves from the merger of two black holes. | `10.1103/PhysRevLett.116.061102` | Supported | Can’t tell — API key unavailable. |
| GW170817 was produced by the merger of two black holes. | `10.1103/PhysRevLett.119.161101` | Not supported | Can’t tell — API key unavailable. |
| DNA has a double-helical structure. | `10.1038/171737a0` | Can’t tell | Can’t tell — OpenAlex has no abstract for this paper. |
