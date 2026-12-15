# Ollama preset

Ollama runs the local models that localdive uses for the brain, the grounder and voice.

1. Install Ollama and keep it running. It listens on `127.0.0.1:11434`.

2. Let localdive detect Ollama and write its config:

   ```sh
   localdive setup
   ```

3. See the profiles and their model tags before downloading anything:

   ```sh
   localdive models list
   ```

4. Pull the profile that fits this machine: `tiny` (8 GB RAM), `balanced` (16 GB), `max` (24 GB+
   GPU or 32 GB Apple Silicon) or `hermes` (Hermes brain):

   ```sh
   localdive models pull balanced
   ```

5. Check the endpoints and permissions:

   ```sh
   localdive doctor
   ```

6. Run a task, or start the overlay:

   ```sh
   localdive do "open the settings page and turn off notifications" --profile balanced
   localdive up
   ```

`localdive models pull` is the only command that downloads models.
