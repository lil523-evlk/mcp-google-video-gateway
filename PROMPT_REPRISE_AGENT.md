# Prompt de reprise pour un autre agent

Tu reprends un projet déjà construit et déployé. Lis d’abord le fichier `ETAT_PROJET.md`, puis `README.md` et `diagnostic-notes.md`. Ne recommence pas la création du dépôt, du service Render ou de l’alias MCP root.

## Objectif

Maintenir et finaliser une passerelle MCP Python accessible depuis Claude Web. La passerelle est hébergée sur Render et expose YouTube, Google Drive et la génération vidéo.

## Dépôt et service existants

Dépôt GitHub : `https://github.com/lil523-evlk/mcp-google-video-gateway`

Dossier local : `/home/ubuntu/mcp-gateway`

Service Render : `mcp-google-video-gateway`

Service ID : `srv-dcfc7ag473hc73a65m80`

URL publique : `https://mcp-google-video-gateway.onrender.com`

URL MCP à utiliser dans Claude Web : `https://mcp-google-video-gateway.onrender.com/mcp`

Branche : `main`

## État confirmé

Le déploiement Render du commit `3f130f6e478ef21a7163c06abf3221d84b6be0ca` est `live`.

`GET /health` renvoie `200`.

`POST /mcp` avec le Bearer Token renvoie `200` et négocie MCP.

`POST /` avec le Bearer Token renvoie également `200`. Cet alias existe pour Claude Web, qui avait envoyé des requêtes à la racine.

`POST /` et `POST /mcp` sans Bearer Token renvoient `401`.

Ne recopie jamais la valeur du Bearer Token dans Git, les fichiers de documentation, les messages ou les logs.

## Outils MCP présents

Le serveur expose :

- `youtube__upload_video`
- `gdrive__upload_file`
- `video__generate_video`

La génération vidéo utilise Python, MoviePy, FFmpeg et OpenCV dans le conteneur Render. Le stockage est temporaire sous `/tmp/mcp-video`.

## Travail non terminé

Les intégrations Google ne sont pas encore authentifiées. Les variables suivantes sont absentes de Render :

```text
YOUTUBE_CLIENT_SECRET_JSON
YOUTUBE_REFRESH_TOKEN
GDRIVE_CLIENT_SECRET_JSON
GDRIVE_REFRESH_TOKEN
```

Les variables déjà présentes sont :

```text
MCP_SECRET_TOKEN
VIDEO_MAX_SCRIPT_BYTES
VIDEO_TIMEOUT_SECONDS
```

N’invente aucune credential Google et ne modifie pas ces variables sans valeurs fournies ou autorisation explicite de l’utilisateur.

Le code actuel utilise OAuth 2.0 avec client JSON et refresh token. Il n’utilise pas une clé API YouTube pour l’upload.

Google Apps Script a été étudié mais n’a pas été créé.

n8n Cloud a été étudié mais aucun compte, workflow, webhook ou credential n’existe. L’utilisateur a demandé de mettre n8n en pause. Ne démarre pas n8n sans nouvelle demande explicite.

## Contraintes de travail

Ne supprime pas le service Render existant.

Ne déclenche pas un nouveau déploiement si aucun changement n’est nécessaire.

Ne change pas le Bearer Token.

Ne publie aucun secret.

Ne modifie pas l’architecture vers n8n, Apps Script ou une base de données sans accord explicite.

Avant toute modification, exécute `git status`, lis les fichiers concernés et vérifie les tests existants.

Après toute modification de code, lance les tests locaux. Si le code est poussé sur `main`, vérifie le nouveau déploiement Render et les routes `/health`, `/mcp` et `/`.

## Prochaine tâche probable

La prochaine tâche probable sera de finaliser l’authentification Google OAuth pour YouTube et Google Drive, ou de choisir n8n Cloud comme solution de remplacement.

Si l’utilisateur choisit OAuth direct :

1. expliquer qu’une autorisation Google initiale est nécessaire ;
2. obtenir ou faire fournir les valeurs OAuth sans les inventer ;
3. configurer les quatre variables Render ;
4. attendre le redéploiement ;
5. tester les uploads avec de petits fichiers ;
6. signaler clairement toute limite du plan Render Free ou du stockage éphémère.

Si l’utilisateur réactive n8n :

1. vérifier d’abord s’il possède un workspace n8n Cloud ;
2. utiliser Managed OAuth2 uniquement si la fonctionnalité est disponible dans son workspace ;
3. ne pas prétendre qu’un workflow ou un webhook existe avant que l’utilisateur l’ait créé ;
4. relier n8n à Render uniquement après avoir reçu les URLs et le secret partagé nécessaires.

## Réponse attendue de l’agent repreneur

Commence par confirmer que tu as compris :

- le service Render est déjà opérationnel ;
- les routes MCP sont déjà corrigées ;
- les credentials Google sont la partie manquante ;
- n8n est en pause.

Puis demande ou traite uniquement la prochaine action décidée par l’utilisateur.
