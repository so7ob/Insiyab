# Insiyab

- Work in the permanent checkout `~/So7ob/Insiyab`. Numbered folders are read-only archives. Use Git branches, tags and release packages for versions. Never edit a live installation or use its data in tests.
- Keep stable releases on `main` and integration on `develop`. Enable `git config --local core.hooksPath .githooks`. No direct pushes to either branch, force pushes, or moving published tags.
- Fetch first. Branch from the latest `origin/develop` as `feature/…`, `fix/…` or `chore/…`. Review the diff, open a pull request into develop, run CI and satisfy required reviews. Use merge commits. Verify merged develop from a clean tree.
- Review the full release delta. Only promote stable develop to main via a checked pull request. Verify tree equality, test the archive and upgrade in isolation, then tag main. See CONTRIBUTING.md.
- Preserve RTL, artwork, licensing, voting contracts, revision checks and account and round isolation. Keep secrets, uploads and private test data out of Git and screenshots.
