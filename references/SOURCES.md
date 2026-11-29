# Reference Sources — Telegram Android 13.2.2 & exteraGram Plugins

This directory stores verified source references, the full Python Plugins SDK, core exteraGram plugin-engine files, and official documentation for developing and optimizing exteraGram plugins targeting **Telegram Android 13.2.2 (7303 / 73039)** and **exteraGram 13.2.2**.

## Pinned Upstream Sources

| Component | Repository / URL | Pinned Commit / Version |
| :--- | :--- | :--- |
| **Telegram for Android 13.2.2 (7303 / 73039)** | https://github.com/DrKLO/Telegram/tree/21f7d109 | `21f7d109` (`update to 13.2.2 (7303)`, 2026-11-12) |
| **exteraGram Android 13.2.2** | https://github.com/exteraSquad/exteraGram/tree/b4d852f4 | `b4d852f4` (`chore: release exteraGram 13.2.2 source`, 2026-11-24) |
| **exteraHook (LSPlant / Xposed API)** | https://github.com/exteraSquad/exteraHook/tree/a7e55504 | `a7e55504` (`exterahook 1.0.1`) |
| **exteraGram Python Plugins SDK Builds** | https://github.com/exteraSquad/plugins-pysdk-builds | `sdk-v1.4.6.4-stable` / `sdk-v1.4.6.5-beta` |
| **Official Plugin Documentation** | https://plugins.exteragram.app/docs | Snapshot saved in `references/exteragram-plugin-docs/` |

## Local Contents

- `references/exteragram-pysdk/` — Complete Python Plugins SDK (`base_plugin.py`, `hook_utils.py`, `client_utils.py`, `android_utils.py`, `file_utils.py`, `intents.py`, `log_utils.py`, `markdown_utils.py`, `ui/*`, `extera_utils/*`, `elyxcore/*`) from `exteraSquad/exteraGram@b4d852f4`.
- `references/exteragram-engine/` — Core Kotlin/Java plugin host, hooks, settings models, Xposed wrappers (`PyMethodHook.kt`, `PyMethodReplacement.kt`, `ClassProxy.java`, `PluginsController.kt`, `HookFilter.kt`, etc.) from `exteraSquad/exteraGram@b4d852f4`.
- `references/exteragram-plugin-docs/` — Markdown copies of the official documentation from `https://plugins.exteragram.app/docs`.
- `references/telegram-13.2.2-index.txt` — Complete list of all 3,047 Java/Kotlin source files in `DrKLO/Telegram@21f7d109`.
- `references/exteragram-13.2.2-index.txt` — Complete list of all 588 `com.exteragram.*` Java/Kotlin source files in `exteraSquad/exteraGram@b4d852f4`.

## Fetching Any Specific Java/Kotlin Source File On Demand

Full upstream Android repositories (`DrKLO/Telegram` ~818 MB, `exteraSquad/exteraGram` ~669 MB) are kept out of the repo to avoid bloat. To fetch any exact source class referenced by a plugin:

```bash
# Telegram 13.2.2 (7303 / 73039) raw file URL template:
curl -sL "https://raw.githubusercontent.com/DrKLO/Telegram/21f7d109/<path-from-telegram-13.2.2-index.txt>"

# exteraGram 13.2.2 raw file URL template:
curl -sL "https://raw.githubusercontent.com/exteraSquad/exteraGram/b4d852f4/<path-from-exteragram-13.2.2-index.txt>"
```
