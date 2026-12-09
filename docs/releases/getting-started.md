# Getting started with Yani AI Local Edition

1. Install Docker Desktop with WSL2 and start the Linux engine.
2. Clone the repository and review `LICENSE` and `docs/releases/1.0.0-release-notes.md`.
3. Run the non-mutating host check:

   ```powershell
   pwsh -File .\scripts\release\yani-system-check.ps1
   ```

4. Start the guided workflow only after all required checks pass:

   ```powershell
   pwsh -File .\scripts\release\install-yani-local.ps1 -Mode guided -AcceptLicense
   ```

5. Confirm service health and inspect safe logs (the no-argument health check targets the development Compose ports; pass the production file and an external env file for a production-profile install):

   ```powershell
   pwsh -File .\scripts\release\yani-health.ps1
   docker compose -f docker-compose.production.yml ps
   docker compose -f docker-compose.production.yml logs --no-color --tail 100 backend worker scheduler
   ```

6. Complete the onboarding checklist in the web application: create the owner account, verify health, configure Ollama, associate a workspace, review memory and execution permissions, and configure backups.

The Local Edition does not deploy to AWS or another paid cloud. Never copy production credentials into `.env`; use the documented secret-provider interfaces for external environments.
