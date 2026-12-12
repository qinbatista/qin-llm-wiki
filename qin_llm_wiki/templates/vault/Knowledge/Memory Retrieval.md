# Memory Retrieval

For a person or role, check the name and project together. For a similar technical problem, compare [[Knowledge/Reusable Lessons/index|lessons]] against current source. Check [[Preferences/index|preferences]] for shared choices.

Use a task selector with the exact project root. Structured projects use the installed Project Memory reader.

```sh
python3 -B project_knowledge.py recall --project-root ROOT --vault VAULT --module combat
```

For a project without a structured index, search its prose from the vault.

```sh
python3 -B "AI Memory/ai_memory.py" recall --project GameOne --query "damage rounding"
```

To check a past outcome, use `search --project GameOne` with `--file src/damage.py` or `--event-id ID`. A text mention cannot establish identity. Read the full result when compact details are truncated.

[[AGENTS|Memory contract]] · [[Knowledge/index|Knowledge]] · [[Start Here]]
