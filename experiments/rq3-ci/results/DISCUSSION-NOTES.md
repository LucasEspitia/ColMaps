# Notes for later discussion

- Playwright supplied a detection path for the specific S2 map interaction failure.
- S3 provides a verified accessibility failure that passed the automated checks on every valid arm.
- S4 exposes the difference between the map-readiness measure and Lighthouse page-level timings. The observed Performance scores do not establish a causal performance improvement.
- The paired workflow cost includes runner scheduling between jobs, stack initialization, browser checks, and teardown. These timings describe the tested runner and fixture conditions.
- Six repetitions per scenario limit conclusions about rare failures. The controlled mutations, deterministic fixtures, and GitHub-hosted environment limit generalization to production workloads.
