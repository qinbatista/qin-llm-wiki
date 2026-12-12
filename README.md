# qin-llm-wiki

Create a private Obsidian vault for project knowledge and searchable work history. Back up the whole vault before updating it. Keep it outside this public repository.

## Create and check a vault

Use Python 3.9 or newer. On Windows, replace `python3` with `py -3`.

```sh
python3 -B -m qin_llm_wiki init --vault MyWiki
python3 -B -m qin_llm_wiki verify --vault MyWiki
python3 -B -m qin_llm_wiki update --vault MyWiki
```

Open the folder in Obsidian and start at **Start Here**. For a named vault, pass the same `--name` on creation and update. If an update reports drift, review the listed files and retirement digests before repeating with `--force-managed`. The generator preserves customized legacy guides and user notes.

## Find a decision

```sh
python3 -B "MyWiki/AI Memory/ai_memory.py" recall --project GameOne --query "critical rounding"
python3 -B "MyWiki/AI Memory/ai_memory.py" search --project GameOne --file src/damage.py --compact
```

Use the installed Project Memory reader for a project with `Memory.json`. Generic recall searches unverified prose. Search returns dated history. Filter by exact path with `--file`. When `details_truncated` is true, search with `--event-id ID` and omit `--compact` to read the full evidence.

## Save an outcome

Use Project Memory’s Ending writer for structured current knowledge. For history alone, run the following commands inside the vault.

```sh
python3 -B "AI Memory/ai_memory.py" record --project GameOne --module combat --event-type feature --summary "Added damage rounding" --reason "Display whole points" --result "Boundary examples passed" --verification-status passed --file src/damage.py
python3 -B "AI Memory/ai_memory.py" render
```

For repair options, run `python3 -B "AI Memory/ai_memory.py" --help`. Preview changes before applying them. Never edit the event store directly or publish the vault.
