# llama.cpp preset

llama.cpp serves one GGUF model with its vision projector over an OpenAI-compatible endpoint on
`127.0.0.1:8080`.

1. Start the server with a vision-capable model and its projector:

   ```sh
   llama-server -m <model.gguf> --mmproj <mmproj.gguf> --host 127.0.0.1 --port 8080
   ```

2. Let localdive detect the server and write its config:

   ```sh
   localdive setup
   ```

3. List the profiles and their model tags:

   ```sh
   localdive models list
   ```

4. If the active profile points at another runtime, open the config and point its brain and eyes at
   `127.0.0.1:8080`:

   ```sh
   localdive config edit
   ```

5. Check the endpoint and permissions:

   ```sh
   localdive doctor
   ```

6. Run a task, or start the overlay:

   ```sh
   localdive do "open the download page and click Save" --profile balanced
   localdive up
   ```

A model without native tool calls still works; localdive falls back to its strict JSON action
format.
