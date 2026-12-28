# Coding agents (Claude Code, Codex, Cursor, Gemini)

Install lexcore once, connect it to your coding agent, then ask the agent what a regulation says.
The agent looks the provision up in lexcore's pinned corpus, quotes it verbatim with its id and
sha256, and tells you which Lean formalisations and written observations rest on it. The MCP
server is read-only: it writes nothing, fetches nothing from the network and runs no Lean.

## What you get

| Harness | What you get | Setup |
|---|---|---|
| Claude Code | MCP server, three skills, `/lexcore:doctor` | [Plugin](#claude-code) |
| OpenAI Codex CLI | MCP server and the same skills | [Plugin or `config.toml`](#codex) |
| Cursor | MCP server | [`.cursor/mcp.json`](#cursor) |
| Gemini CLI, Antigravity CLI | MCP server | [`gemini mcp add`](#gemini-cli) |

The MCP tools: `get_provision`, `search_provisions`, `list_observations`,
`check_marker_coverage`, `coverage_summary` and `drift_status` (see
[AGENTS.md](../../AGENTS.md#look-things-up-over-mcp-lexcore-mcp)). The server's instructions
carry the citation rules, so harnesses without skills still get them.

The skills:

| Skill | Use |
|---|---|
| `lexcore-cite` | Look up a provision and quote it verbatim with its id, sha256, version date and source |
| `lexcore-check-coverage` | Check that a formalisation's observations account for every exception in the provisions it cites |
| `lexcore-formalise` | For contributors: write or extend a formalisation following [FORMALISATION.md](../../FORMALISATION.md) |

## Install lexcore

The plugin and the MCP configurations below run the `lexcore` on your `PATH`; they do not
download anything. lexcore is not published to PyPI or any registry, so install it from GitHub
or from a clone with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/esploro-group/lexcore
# or, from a clone:
uv tool install /path/to/lexcore
command -v lexcore
```

The installed package carries the corpus, `index/registry.json` and the jurisdiction register,
so the server answers without a checkout. Run `uv tool upgrade lexcore` (or reinstall from the
clone) to pick up newly pinned provisions. When the agent runs inside a lexcore checkout, the
server reads that checkout's `corpus/` instead.

If `lexcore` is missing, the plugin's MCP server stops with a message that says how to install
it. If it is installed somewhere not on the agent's `PATH`, set `LEXCORE_BIN` to its full path.

## Claude Code

From your shell:

```bash
claude plugin marketplace add esploro-group/lexcore
claude plugin install lexcore@lexcore
```

or inside a session:

```text
/plugin marketplace add esploro-group/lexcore
/plugin install lexcore@lexcore
```

The marketplace is the lexcore repository itself (`.claude-plugin/marketplace.json`). While the
repository is private, adding it needs GitHub access to it. Start a new session, then run
`/lexcore:doctor` to check the setup.

To try a local checkout without installing: `claude --plugin-dir /path/to/lexcore`. To add only
the MCP server, without skills: `claude mcp add lexcore -- lexcore mcp`.

## Codex

### Plugin (MCP server and skills)

Codex reads the same marketplace file:

```bash
codex plugin marketplace add esploro-group/lexcore
codex plugin add lexcore@lexcore
```

This installs the `lexcore` MCP server and the skills (listed as `lexcore:lexcore-cite` and so
on). Pick one from `/skills` or by typing `$`, or describe the task and let Codex choose.

### MCP server only

```bash
codex mcp add lexcore -- lexcore mcp
```

or in `~/.codex/config.toml` (or `.codex/config.toml` in a trusted project):

```toml
[mcp_servers.lexcore]
command = "lexcore"
args = ["mcp"]
startup_timeout_sec = 20
```

### AGENTS.md is for contributors

The repository's [AGENTS.md](../../AGENTS.md) tells agents how to change lexcore itself, including
how to point lean-lsp-mcp at a checkout for proof work. To use lexcore from another project, use
the skills, or paste this into your project's `AGENTS.md`:

```markdown
## Citing financial regulation with lexcore

Use the lexcore MCP tools. Quote legal text only from `get_provision`, verbatim, with its id,
sha256, `as_of` and `source_url`; never from memory, and never compute or edit a hash. If
`sha256_verified` is null the text is withheld under its licence: cite the id and hash only.
If the text ends mid-sentence (for example with "to", "—", ":" or "if"), it is an opening clause:
fetch each id in its `children` and quote them together; never call it truncated.
Find ids with `search_provisions`. lexcore's observations are readings of the text, not legal
advice, and have had no legal review unless a module says so.
```

## Cursor

`.cursor/mcp.json` in your project (or `~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "lexcore": {
      "type": "stdio",
      "command": "lexcore",
      "args": ["mcp"]
    }
  }
}
```

Add the [AGENTS.md snippet](#agentsmd-is-for-contributors) to your project's rules.

## Gemini CLI

```bash
gemini mcp add -s user lexcore lexcore mcp
```

or in `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "lexcore": {
      "command": "lexcore",
      "args": ["mcp"]
    }
  }
}
```

Antigravity CLI keeps MCP servers in `~/.gemini/config/mcp_config.json` with the same
`mcpServers` shape; `agy mcp add lexcore lexcore mcp` adds it from the shell.

## Worked example

A headless Claude Code run with the plugin loaded from a checkout (`claude -p --plugin-dir .`),
started in an empty directory so the server used the installed package's corpus. The session
reported the server `plugin:lexcore:lexcore` as connected and the three skills as loaded.

**User:** Using the lexcore-cite skill, quote FSMA 2000 section 21(3)
(id `legislation-uk:ukpga/2000/8/section/21(3)`) verbatim with its sha256.

**Agent** loads `lexcore:lexcore-cite`, then calls:

```text
get_provision {"id": "legislation-uk:ukpga/2000/8/section/21(3)"}
-> {"id": "legislation-uk:ukpga/2000/8/section/21(3)", "source": "legislation-uk",
    "doc": "ukpga/2000/8/section/21", "kind": "rule",
    "heading": "Restrictions on financial promotion.", "as_of": "2026-07-15",
    "sha256": "e45adcda6376975cbae854827e6b22a0449691a6b7b778be3aef63f28bd212d2",
    "sha256_verified": true, "source_url": "https://www.legislation.gov.uk/ukpga/2000/8/section/21/3", ...}
```

and answers:

```text
> In the case of a communication originating outside the United Kingdom, subsection (1) applies
> only if the communication is capable of having an effect in the United Kingdom.

legislation-uk:ukpga/2000/8/section/21(3)
sha256 e45adcda6376975cbae854827e6b22a0449691a6b7b778be3aef63f28bd212d2 (verified), as of 2026-07-15
https://www.legislation.gov.uk/ukpga/2000/8/section/21/3 (OGL-3.0)
Contains public sector information licensed under the Open Government Licence v3.0.
```

The same request through `codex exec` with the plugin installed made the same `get_provision`
call on the `lexcore` server and quoted the same text and hash.

## Troubleshooting

| Symptom | Fix |
|---|---|
| The `lexcore` MCP server shows as failed | Run `command -v lexcore` in a new shell and install it if missing (see [Install lexcore](#install-lexcore)). GUI apps may not see your shell's `PATH`: set `LEXCORE_BIN` (plugin) or use the absolute path as `command`. |
| A provision you expect is not found | It may not be pinned yet: `coverage_summary` lists what is. An old install has an old corpus: upgrade it. |
| `text` ends mid-sentence (FSMA s21(1) ends "inducement to") | It is an opening clause whose paragraphs are separate provisions. Fetch each id in `children` and quote them together. Only `sha256_verified: false` means the corpus copy is damaged. |
| `text` is null | The source's licence does not allow redistribution (`store_text: false`). Cite the id, hash and `source_url`. |
| Observations or coverage are empty | The server is reading a corpus without `index/registry.json` next to it. Reinstall lexcore, or run the agent inside a checkout. |
| `sha256_verified` is false | The corpus copy is corrupted. Reinstall, and report it if it persists. |
