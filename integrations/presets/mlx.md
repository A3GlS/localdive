# MLX preset

On Apple Silicon, mlx-vlm serves a vision-language model over an OpenAI-compatible endpoint on
`127.0.0.1:8080`.

1. Install mlx-vlm, then start the server with a vision-language model:

   ```sh
   mlx_vlm.server --model <hf-model>
   ```

   The server listens on `127.0.0.1:8080` by default.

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
   localdive do "open the report and scroll to the summary" --profile balanced
   localdive up
   ```

A model without native tool calls still works; localdive falls back to its strict JSON action
format.
