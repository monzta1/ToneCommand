# CLI model arguments (#306, part 1)

Claude and Grok model names are validated when saving their settings and again
immediately before both blocking and streaming process creation. Accepted names
are empty or at most 128 ASCII characters: a leading letter/digit followed by
letters, digits, dot, underscore, colon, slash or hyphen. Shell metacharacters,
whitespace, quotes, control characters, option-like names and other types are
refused without displaying the rejected input. Existing invalid selected values
are not re-saved. The rejected save leaves file and environment unchanged.

Process environment values are data, not shell-quoted source. Dotenv syntax is
still parsed normally; its resulting model name must pass the same validator.
Blank Claude models retain the default, blank Grok models omit its model flag.
API-based model IDs and provider selection are unchanged.

This does not close #306 in full. Model validation is not a CLI sandbox,
tool restriction, prompt-transport qualification or process-tree proof.
The [Claude CLI reference](https://code.claude.com/docs/en/cli-reference)
documents a tool selection flag; the
[Grok headless guide](https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/14-headless-mode.md)
explicitly warns that its tool allowlist retains MCP meta-tools unless denied.
Appending a guessed flag is therefore not a sufficient claim of tool isolation.
Exact-version/binary argument, capability and lifetime tests remain a separate
follow-up. No account, CLI installation or managed policy is changed here.
