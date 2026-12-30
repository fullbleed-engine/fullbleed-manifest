# Fullbleed PDF

Ask a coding agent to turn local HTML, Markdown or line items into a PDF.
The plugin contains three skills and example documents. It adds no server,
startup hook or account. The renderer runs locally. Your agent can still
share context with its provider under your client settings.

## Install in one client

Review this directory and use a terminal with Git and a recent client.

### Codex

```sh
codex plugin marketplace add fullbleed-engine/fullbleed-manifest
codex plugin add fullbleed@fullbleed-engine
```

### Claude Code

```sh
claude plugin marketplace add https://github.com/fullbleed-engine/fullbleed-manifest.git
claude plugin install fullbleed@fullbleed-engine
```

Start a fresh session in a writable project. The first render downloads a
pinned package. Install only the prerequisites for the skill you choose.

| Skill | Tools | Try asking |
| --- | --- | --- |
| [HTML to PDF](skills/html-to-pdf/SKILL.md) | [uv](https://docs.astral.sh/uv/) and Python 3.11 | Use Fullbleed to render the Night ferry sample. Show me the PDF, the CSS and a preview. |
| [Markdown to PDF](skills/markdown-to-pdf/SKILL.md) | Node.js 22 and npm | Use Fullbleed to print the field notes in black and white on Letter paper. |
| [Invoice](skills/invoice/SKILL.md) | uv and Python 3.11 | Make a sample Fullbleed invoice with two hours at USD 150 and a 5% sample tax. Check the USD 315 total and keep the editable project. |

Each skill links to its sample or creates a fictional project. You can
also run the commands in each `SKILL.md` yourself from a clean folder.
Use the [agent guide](https://docs.fullbleed.dev/guides/ai-agents/)
for the separate engine skill and MCP setup.
