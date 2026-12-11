# NEXUS Defect Log

A record of real defects, written down as they were found during development. Nothing here was staged or made up afterwards.
Every fix has a regression test that was seen to fail before the fix.

| ID | Phase | Symptom | How it was found | Root cause | Fix | Regression test |
|---|---|---|---|---|---|---|
| D-001 | 1 | CITY-04 failed: an arterial road's speed (60 km/h) was reported as not one of the allowed speeds | First test run: pytest assertion message showed `16.666666666666668 * 3.6` vs `60.0` | Exact `==` comparison of floating-point values: 60 / 3.6 × 3.6 = 60.00000000000001 in IEEE-754 binary arithmetic | Compare with a tolerance (`pytest.approx`) | CITY-04 (fails with exact comparison, passes with tolerance) |
