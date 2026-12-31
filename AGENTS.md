# Fixture maintenance

- Keep cases small, synthetic and bounded. Use only this site's routes; no production targets, real credentials or external network calls.
- `build.py` owns `docs/` and `expectations.json`. Edit sources and regenerate; expected outcomes stay outside the served tree.
- Reproduce a scanner defect before adding its fixture. Preserve the correct browser behavior when the scanner fails; report unsupported behavior and incomplete coverage explicitly.
- Test actual browser interactions and HTTP outcomes. Do not replace assertions with source-string checks or silently relax expectations to make a run green.
- GitHub Pages covers static behavior. Use the loopback server for methods, headers, changing responses, streaming and HTTP statuses.
- Use a short-lived branch and pull request against `main` for subsequent changes. Keep validation and documentation synchronized with behavior.
