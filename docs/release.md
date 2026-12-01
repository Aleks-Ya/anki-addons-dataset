# Release a new app version
Release a new version of this repository:

1. Checkout branch `main`
2. Pass Sonar Qube analysis (skill `/push`):
    1. Upgrade Python packages: `./uv_update.sh`
    2. Execute unit-tests: `uv run pytest`
    3. Execute integration tests: `uv run pytest tests_integration`
    4. Push changes: `git push`
    5. Review GitHub Actions: https://github.com/Aleks-Ya/anki-addons-dataset/actions
    6. Review Sonar Qube report: https://sonarcloud.io/summary/overall?id=Aleks-Ya_anki-addons-dataset&branch=main
3. Increment the version and create a GitHub release (skill `/release`):
    1. Choose the next version from the latest release tag (`v2.3.0`): patch `2.3.1`, minor `2.4.0` or major `3.0.0`
    2. Bump to it and tag it: `uv run bump-my-version bump --new-version 2.4.0 --tag`
    3. Push branch and tags: `git push origin HEAD --tags`
    4. Create a release from the tag: https://github.com/Aleks-Ya/anki-addons-dataset/releases
    5. Wait for GitHub Actions to finish publishing to PyPI: https://github.com/Aleks-Ya/anki-addons-dataset/actions
    6. Verify the version: `uvx --refresh anki-addons-dataset info`
    7. Bump to the next development version and push: `uv run bump-my-version bump patch && git push`

The Sonar Qube report is automatically updated in GitHub Actions.

Publishing to PyPI: [pypi.md](pypi.md).
