# MCP Google + Video Gateway pour Render

Passerelle MCP Python unique exposant un endpoint Streamable HTTP sur `/mcp` et trois outils préfixés :

- `youtube__upload_video`
- `gdrive__upload_file`
- `video__generate_video`

Les intégrations YouTube et Google Drive utilisent `google-api-python-client` et des refresh tokens OAuth 2.0. Le conteneur Render est éphémère : les fichiers générés et les vidéos ne sont jamais considérés comme persistants.

## Architecture

```text
Client MCP
   |
   | HTTPS + Authorization: Bearer ...
   v
Render /mcp
   |
   +-- youtube__upload_video  -> YouTube Data API v3 / OAuth refresh token
   +-- gdrive__upload_file    -> Google Drive API / OAuth refresh token
   +-- video__generate_video   -> Python + moviepy/OpenCV + ffmpeg
```

## Prérequis

- Projet Google Cloud.
- API **YouTube Data API v3** activée pour YouTube.
- API **Google Drive API** activée pour Drive.
- Deux clients OAuth de type **Desktop app** (ou un client compatible), avec les scopes demandés par l’application.
- Un compte Render capable de créer un Web Service depuis un Blueprint.

## Créer les identifiants OAuth

Dans Google Cloud Console :

1. Créer ou sélectionner un projet.
2. Configurer l’écran de consentement OAuth et ajouter votre compte comme utilisateur de test si l’application est externe.
3. Activer YouTube Data API v3 et Google Drive API.
4. Créer un identifiant OAuth **Desktop app** et télécharger le JSON client.
5. Répéter ou réutiliser un client approprié pour Drive.

Les scopes utilisés par le code sont :

- YouTube : `https://www.googleapis.com/auth/youtube.upload`
- Drive : `https://www.googleapis.com/auth/drive.file`

## Générer les refresh tokens localement

Le dépôt ne stocke jamais les tokens. Utilisez un petit script local avec le JSON client téléchargé :

```bash
python -m venv .venv
. .venv/bin/activate
pip install google-auth google-auth-oauthlib
python - <<'PY'
from google_auth_oauthlib.flow import InstalledAppFlow

for label, client_file, scopes in [
    ("youtube", "youtube_client_secret.json", ["https://www.googleapis.com/auth/youtube.upload"]),
    ("drive", "gdrive_client_secret.json", ["https://www.googleapis.com/auth/drive.file"]),
]:
    flow = InstalledAppFlow.from_client_secrets_file(client_file, scopes)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print(f"{label}_refresh_token={creds.refresh_token}")
PY
```

Conservez uniquement les valeurs `refresh_token`. Si Google ne renvoie pas un nouveau refresh token, révoquez l’autorisation existante puis recommencez avec `prompt="consent"`.

## Variables Render

Dans Render, définissez les variables suivantes. Les valeurs `*_CLIENT_SECRET_JSON` doivent être le contenu JSON brut sur une seule valeur de variable ; Render accepte les retours à la ligne dans ses champs secrets, mais un JSON compact est préférable.

| Variable | Description |
|---|---|
| `MCP_SECRET_TOKEN` | Secret Bearer utilisé par le client MCP |
| `YOUTUBE_CLIENT_SECRET_JSON` | JSON OAuth client pour YouTube |
| `YOUTUBE_REFRESH_TOKEN` | Refresh token YouTube |
| `GDRIVE_CLIENT_SECRET_JSON` | JSON OAuth client pour Drive |
| `GDRIVE_REFRESH_TOKEN` | Refresh token Drive |

Ne committez jamais ces valeurs dans Git.

## Publier le dépôt sur GitHub

Le dépôt local est initialisé avec un commit initial sur la branche `main`. Créez d’abord un dépôt vide sur GitHub, sans README, licence ni `.gitignore`, puis remplacez `VOTRE_COMPTE` et `mcp-google-video-gateway` dans les commandes suivantes :

```bash
cd /chemin/vers/mcp-gateway
git remote add origin https://github.com/VOTRE_COMPTE/mcp-google-video-gateway.git
git push -u origin main
```

Pour utiliser SSH à la place de HTTPS :

```bash
git remote add origin git@github.com:VOTRE_COMPTE/mcp-google-video-gateway.git
git push -u origin main
```

Si le dépôt GitHub contient déjà des commits, créez plutôt un dépôt vide ou synchronisez-le explicitement avant le push afin d’éviter un conflit d’historique.

## Déployer sur Render

1. Connectez-vous à Render et ouvrez **Dashboard > New > Blueprint**.
2. Si nécessaire, choisissez **Connect GitHub** et autorisez Render à accéder au dépôt concerné. Pour un dépôt privé, autorisez explicitement le dépôt dans les paramètres GitHub/Render.
3. Sélectionnez le dépôt GitHub et la branche `main`.
4. Render lit `render.yaml`, détecte le Web Service Docker `mcp-google-video-gateway` et prépare le plan du Blueprint.
5. Vérifiez que le plan utilise `runtime: docker`, `plan: free`, `dockerfilePath: ./Dockerfile` et `healthCheckPath: /health`, puis appliquez le Blueprint.
6. Dans l’écran **Environment** du service, renseignez les cinq variables secrètes : `MCP_SECRET_TOKEN`, `YOUTUBE_CLIENT_SECRET_JSON`, `YOUTUBE_REFRESH_TOKEN`, `GDRIVE_CLIENT_SECRET_JSON` et `GDRIVE_REFRESH_TOKEN`.
7. Enregistrez les variables et attendez le build/deploy initial. Les valeurs `sync: false` ne sont jamais écrites dans Git et doivent être saisies dans Render.
8. Vérifiez :

```bash
curl https://VOTRE-SERVICE.onrender.com/health
# {"status":"ok","service":"render-mcp-gateway"}
```

Le service peut démarrer et répondre au health check avant la saisie des secrets. Dans ce cas, l’application journalise que `MCP_SECRET_TOKEN` est absent et refuse toutes les requêtes `/mcp` avec `401`; aucun token de remplacement n’est généré. Ajoutez les cinq secrets dans Render puis déclenchez ou attendez le redéploiement pour activer MCP.

Après le premier déploiement, les pushes sur `main` déclenchent normalement un nouveau déploiement automatique si l’auto-deploy est activé dans Render. Le service peut être mis en veille sur le plan gratuit ; le premier appel après une période d’inactivité peut donc subir un cold start.

Le démarrage exécute `scripts/bootstrap_oauth.py`, qui écrit seulement les JSON clients dans `/tmp/mcp-oauth` avec les permissions `0600`. Les refresh tokens restent dans l’environnement et sont injectés en mémoire lors de la construction des credentials.

## Tester l’authentification

Sans token, `/mcp` doit répondre `401` :

```bash
curl -i -X POST https://VOTRE-SERVICE.onrender.com/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Avec le token :

```bash
curl -i -X POST https://VOTRE-SERVICE.onrender.com/mcp \
  -H "Authorization: Bearer $MCP_SECRET_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## Configuration d’un client MCP

Pour un client compatible Streamable HTTP, utilisez :

```json
{
  "mcpServers": {
    "render-gateway": {
      "url": "https://VOTRE-SERVICE.onrender.com/mcp",
      "headers": {
        "Authorization": "Bearer VOTRE_MCP_SECRET_TOKEN"
      }
    }
  }
}
```

## Génération vidéo

`video__generate_video` exécute du Python dans le conteneur avec :

- pas de shell (`subprocess` reçoit directement l’interpréteur Python) ;
- limite de taille du script (`VIDEO_MAX_SCRIPT_BYTES`, 50 000 par défaut) ;
- timeout (`VIDEO_TIMEOUT_SECONDS`, 120 secondes par défaut) ;
- répertoire temporaire `/tmp/mcp-video` ;
- ffmpeg, OpenCV système et MoviePy installés.

Le script doit créer le fichier indiqué par `OUTPUT_PATH`, par exemple :

```python
from moviepy import ColorClip

clip = ColorClip(size=(640, 360), color=(20, 40, 80), duration=2)
clip.write_videofile(OUTPUT_PATH, fps=24, codec="libx264", audio=False)
clip.close()
```

Cette fonctionnalité est volontairement éphémère. Pour conserver la vidéo, appelez ensuite `youtube__upload_video` ou `gdrive__upload_file` dans la même instance tant que le fichier existe. Les plans gratuits Render peuvent suspendre ou redémarrer le service ; aucune vidéo locale ne doit être considérée comme durable.

## Développement local

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export MCP_SECRET_TOKEN=dev-token
python -m pytest -q
python -m app.main
```

## Limites et sécurité

Cette passerelle est conçue pour un usage privé et contrôlé. Le Bearer token doit être long, aléatoire et transmis uniquement via HTTPS. L’outil vidéo exécute du code Python fourni par l’appelant : ne rendez pas le service public et ne partagez pas le token avec des utilisateurs non fiables. Pour une exécution multi-utilisateur, isolez chaque job dans un worker ou une sandbox dédiée avec quotas CPU, mémoire, disque et réseau.


## Transfert du projet

L’état précis du déploiement, les éléments terminés, les credentials encore absents et les pistes mises en pause sont documentés dans [ETAT_PROJET.md](ETAT_PROJET.md). Un prompt autonome destiné à un autre agent se trouve dans [PROMPT_REPRISE_AGENT.md](PROMPT_REPRISE_AGENT.md). Les notes techniques du diagnostic Claude Web et Render sont dans [diagnostic-notes.md](diagnostic-notes.md).
