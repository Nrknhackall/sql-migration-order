# SQL Migration Order

Offline filename inventory for Flyway-style versioned SQL migrations. It lists discovered versions in numeric order and detects duplicate version identifiers (including equivalent forms such as `1` and `1.0`) and `.sql` files that do not match the naming convention. SQL file contents are never opened. Python 3.11+; standard library only.

## Naming and usage

Accepted names use `V<version>__<description>.sql`, for example `V1__create_users.sql` and `V2.3__add_index.sql`.

```powershell
python sql_migration_order.py .\migrations
python -m unittest discover -s tests -v
```

The scan is recursive and read-only. It checks filenames only and does not connect to or modify a database, infer missing versions, validate SQL syntax, or confirm migration compatibility. Exit codes: `0` no findings, `1` naming/version findings, `2` directory error.

JSON output escapes undecodable filename code points so it remains valid UTF-8 for downstream tools.

## License

MIT. See [LICENSE](LICENSE).
