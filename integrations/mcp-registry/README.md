# Vendored MCP registry schema

`server.schema.json` is a verbatim copy of the MCP registry server.json schema at
https://raw.githubusercontent.com/modelcontextprotocol/registry/main/docs/reference/server-json/draft/server.schema.json
(draft-07, `$id` inside the file). It is vendored so the test suite validates `server.json`
offline and cannot be broken by a remote change without a visible diff here.

To update it, fetch the URL above, replace the file, and run
`uv run --with pytest pytest integrations -q`. Bump the `$schema` URL in `server.json` only when
the registry publishes a newer dated schema.
