# Diagnostic Claude Web / Render — 2026-12-15

## Sources externes

- Claude custom connectors: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
  - Claude Web supporte les connecteurs MCP distants avec une URL incluant le chemin exact, par exemple `/mcp`.
  - Modes de connexion: OAuth, API key ou aucun.
  - Pour une API key, `Authorization: Bearer` ajoute le préfixe Bearer automatiquement.
- Claude MCP docs: https://code.claude.com/docs/en/mcp
  - Les serveurs HTTP distants utilisent une URL MCP et le transport HTTP/Streamable HTTP.

## Constats Render

- Service: `mcp-google-video-gateway`
- URL: `https://mcp-google-video-gateway.onrender.com`
- Le diagnostic a reproduit `POST /mcp` authentifié avec `initialize` HTTP 200 et `tools/list` HTTP 200.
- Les logs Render ont montré plusieurs requêtes Claude `POST / HTTP/1.1` en 404, notamment à 18:02:12 et 18:05:41 UTC.
- Le commit `3f130f6` ajoute un alias sécurisé `POST /` vers `/mcp`, mais le déploiement `dep-dcgo3u142hec739aidag` était encore `update_in_progress` pendant les premiers tests; les 404 observés après le build provenaient de l’ancienne instance.
- Le token Bearer configuré est stocké dans Render; sa valeur ne doit pas être recopiée dans ce fichier.

## Résultat final

À 18:10:42 UTC, Render a terminé `dep-dcgo3u142hec739aidag` avec `deployStatus: succeeded`; le déploiement est `live` et l’ancienne instance est `deactivated`.

Les tests de production ont donné `GET /health` = 200, `POST /` avec le Bearer = 200 et négociation MCP réussie, `POST /mcp` avec le Bearer = 200, puis `POST /` et `POST /mcp` sans Bearer = 401.

Les seuls noms de variables actuellement présents dans Render sont `MCP_SECRET_TOKEN`, `VIDEO_MAX_SCRIPT_BYTES` et `VIDEO_TIMEOUT_SECONDS`. Les quatre variables OAuth Google ne sont pas configurées : `YOUTUBE_CLIENT_SECRET_JSON`, `YOUTUBE_REFRESH_TOKEN`, `GDRIVE_CLIENT_SECRET_JSON` et `GDRIVE_REFRESH_TOKEN`.
