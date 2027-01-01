# Data sources and licences

| File | Source | Licence |
| --- | --- | --- |
| `words.txt` | [English Speller Database (SCOWL)](https://wordlist.aspell.net), British spelling, size 80. Possessives, single letters and entries with punctuation were removed. | Permissive; the required notice is in `words-licence.txt` |
| `phrases.txt` | Multi-word and hyphenated entries from [Open English WordNet](https://en-word.net) 2025+. Accents were removed. | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `abbreviations.json`, `indicators.json`, `clue_types.json` | Written for this project | Same as the project |
| `models.toml` | Written for this project | Same as the project |

The thesaurus is Open English WordNet 2025+ (CC BY 4.0), derived from
Princeton WordNet. It is too large to keep in the repository, so install it
once with:

```bash
uv run python -m wn download "oewn:2025+"
```
