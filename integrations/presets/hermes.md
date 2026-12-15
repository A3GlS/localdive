# Hermes Agent preset

There are two independent connections. Use the plugin to give Hermes localdive tools, or use the
`hermes` profile to make a Hermes model localdive's brain. They can be used together.

## Give Hermes the localdive tools (plugin)

1. Install localdive on the same machine:

   ```sh
   uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
   localdive setup
   ```

2. Install the plugin. From a clone of this repository:

   ```sh
   cp -r integrations/hermes ~/.hermes/plugins/localdive
   hermes plugins enable localdive
   ```

   Once the catalog entry `integrations/hermes/plugin-catalog-localdive.yaml` is published,
   `hermes plugins install localdive` does the same.

3. Check that Hermes lists the plugin and its 12 tools:

   ```sh
   hermes plugins list
   ```

4. Ask Hermes to take a screenshot or click something. It calls `localdive_screenshot`,
   `localdive_click` and the other tools directly.

## Give Hermes the localdive tools (MCP)

If you prefer the MCP server instead of the plugin:

```sh
hermes mcp add localdive --command uvx --args --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
hermes mcp list
```

After the first PyPI release, the shorter MCP command is `uvx localdive mcp`.

## Use a Hermes model as localdive's brain

The `hermes` profile uses a Nous Research Hermes model as the brain.

```sh
localdive models list
localdive models pull hermes
localdive doctor
localdive do "open the download page and scroll to the summary" --profile hermes
```

`localdive models list` prints the exact model tags for this machine and profile before anything is
downloaded.
