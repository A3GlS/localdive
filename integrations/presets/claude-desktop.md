# Claude Desktop preset

Claude Desktop drives localdive through the MCP server. localdive runs locally, so Claude gets the
screen and input tools of this machine.

1. Install localdive:

   ```sh
   uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
   localdive setup
   localdive doctor
   ```

2. Merge the entry from `integrations/mcp-clients/claude-desktop.json` into
   `claude_desktop_config.json`:

   - macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
   - Linux: `~/.config/Claude/claude_desktop_config.json`
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`

3. Restart Claude Desktop. The tools appear under the MCP server named `localdive`.

4. In a chat, ask Claude to take a screenshot or to click something. Claude calls
   `localdive_screenshot`, `localdive_click` and the other localdive tools.

On macOS, approve Screen Recording, Accessibility and Microphone for the app that runs localdive when
asked; `localdive doctor` reports which permissions are missing.
