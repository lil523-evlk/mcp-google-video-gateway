# État du projet MCP Google + vidéo

**Date de référence : 16 décembre 2026**

Ce document décrit l’état réel de la passerelle MCP au moment du transfert à un autre agent. Le code déployé concerne le serveur MCP Python sur Render. Les intégrations OAuth Google n’ont pas encore été configurées.

## Objectif initial

Le projet vise à fournir un serveur MCP distant utilisable depuis Claude Web. Le serveur doit exposer trois outils :

- `youtube__upload_video` pour envoyer une vidéo vers YouTube ;
- `gdrive__upload_file` pour envoyer un fichier vers Google Drive ;
- `video__generate_video` pour générer une vidéo temporaire dans le conteneur Render.

L’accès MCP est protégé par un Bearer Token. Le serveur est hébergé sur Render avec Docker.

## Dépôt et hébergement

Le dépôt GitHub est :

```text
https://github.com/lil523-evlk/mcp-google-video-gateway
```

Le dépôt local de travail est :

```text
/home/ubuntu/mcp-gateway
```

Le service Render est :

```text
Nom : mcp-google-video-gateway
ID : srv-dcfc7ag473hc73a65m80
URL : https://mcp-google-video-gateway.onrender.com
Dashboard : https://dashboard.render.com/web/srv-dcfc7ag473hc73a65m80
Branche : main
Runtime : Docker
Plan : free
Healthcheck : /health
```

## Ce qui est terminé

### Code Python et transport MCP

Le serveur utilise le SDK officiel MCP `FastMCP`, le transport Streamable HTTP stateless, Starlette et Uvicorn. Le conteneur écoute sur `0.0.0.0` et utilise la variable `PORT` fournie par Render.

Le endpoint MCP principal est :

```text
https://mcp-google-video-gateway.onrender.com/mcp
```

Un alias protégé `POST /` a été ajouté, car Claude Web avait envoyé des requêtes à la racine malgré l’URL MCP configurée avec `/mcp`.

### Authentification Bearer

Le middleware vérifie l’en-tête suivant sur `/mcp` et sur `POST /` :

```http
Authorization: Bearer <MCP_SECRET_TOKEN>
```

`GET /health` reste public pour que Render puisse effectuer son healthcheck. Aucun token de remplacement n’est généré si `MCP_SECRET_TOKEN` manque.

### Déploiement Render

Le commit de correction est :

```text
3f130f6e478ef21a7163c06abf3221d84b6be0ca
```

Message du commit :

```text
Support Claude Web root POST compatibility alias
```

Le déploiement Render correspondant est :

```text
dep-dcgo3u142hec739aidag
```

Il est terminé avec le statut `live`. L’événement de fin de déploiement indique `succeeded` à 18:10:42 UTC le 15 décembre 2026.

### Vérifications de production

Les tests suivants ont été exécutés après la mise en ligne :

| Requête | Résultat |
|---|---:|
| `GET /health` | `200` |
| `POST /` avec le Bearer Token | `200`, négociation MCP réussie |
| `POST /mcp` avec le Bearer Token | `200`, négociation MCP réussie |
| `POST /` sans token | `401` |
| `POST /mcp` sans token | `401` |

La négociation `initialize` et l’appel `tools/list` fonctionnent sur `/mcp`. Les trois outils apparaissent dans la liste MCP.

### Génération vidéo

`video__generate_video` exécute un script Python limité dans `/tmp/mcp-video`. Le script doit produire un fichier MP4 dans le chemin fourni par `OUTPUT_PATH`.

Les limites sont contrôlées par :

```text
VIDEO_TIMEOUT_SECONDS=120
VIDEO_MAX_SCRIPT_BYTES=50000
```

Le Dockerfile installe FFmpeg, OpenCV système et MoviePy. Les fichiers vidéo locaux sont éphémères et peuvent disparaître lors d’un redémarrage ou d’un remplacement de l’instance Render.

### Documentation et fichiers techniques

Les principaux fichiers sont :

```text
app/main.py                 Serveur MCP, outils, middleware Bearer
Dockerfile                  Image Python, FFmpeg, OpenCV et MoviePy
render.yaml                 Blueprint Render Docker
requirements.txt            Dépendances Python
scripts/bootstrap_oauth.py  Préparation des fichiers OAuth temporaires
README.md                   Documentation technique générale
tests/test_gateway.py       Tests locaux du serveur et de l’alias root
```

## Ce qui n’est pas terminé

### OAuth YouTube et Google Drive

Les outils YouTube et Google Drive sont présents dans le code, mais ils ne sont pas encore opérationnels en production. Ils attendent les quatre variables suivantes :

```text
YOUTUBE_CLIENT_SECRET_JSON
YOUTUBE_REFRESH_TOKEN
GDRIVE_CLIENT_SECRET_JSON
GDRIVE_REFRESH_TOKEN
```

Ces variables ne sont pas configurées dans Render. Les seules variables actuellement présentes sont :

```text
MCP_SECRET_TOKEN
VIDEO_MAX_SCRIPT_BYTES
VIDEO_TIMEOUT_SECONDS
```

Aucune valeur OAuth n’a été inventée ou ajoutée.

Le code actuel utilise des refresh tokens OAuth 2.0. Il ne demande pas de clé API YouTube à chaque utilisation. Une autorisation initiale Google reste nécessaire pour obtenir les refresh tokens.

### Google Apps Script

L’option Google Apps Script a été étudiée, mais aucun script Apps Script n’a été créé, déployé ou relié au dépôt. Cette piste est abandonnée pour le moment.

Ses limites identifiées sont une durée maximale d’exécution d’environ six minutes et une limite de taille des requêtes POST qui la rendent moins adaptée aux vidéos volumineuses.

### n8n

L’option n8n Cloud a également été étudiée, mais aucun compte, workflow, webhook ou credential n’a été créé. Aucune modification n’a été faite dans le dépôt pour n8n.

La décision actuelle est de mettre n8n en pause. Il ne faut pas lancer cette intégration sans nouvelle instruction.

### Connexion Claude Web

Le serveur est prêt côté HTTP et MCP. Pour Claude Web, le connecteur doit utiliser :

```text
https://mcp-google-video-gateway.onrender.com/mcp
```

L’authentification doit être configurée en API key afin que Claude envoie le Bearer Token. Si un ancien connecteur conserve l’échec `404`, il faut le supprimer et le recréer après le déploiement du commit `3f130f6`.

## Sécurité connue

Le Bearer Token MCP protège l’accès au serveur. Il ne donne aucun droit YouTube ou Google Drive.

L’outil `video__generate_video` exécute du code Python transmis par l’appelant. Le serveur doit donc rester privé et le Bearer Token ne doit pas être partagé avec des utilisateurs non fiables.

Les secrets ne doivent pas être commités dans Git, dans ce document ou dans les logs. La valeur réelle de `MCP_SECRET_TOKEN` n’est pas reproduite ici.

## Prochaines étapes recommandées

L’agent qui reprend le projet doit commencer par confirmer l’état de Render et du dépôt. Il ne doit pas recréer le service ni modifier l’architecture sans raison.

La suite dépend du choix OAuth :

1. obtenir une autorisation Google pour YouTube et Drive ;
2. renseigner les quatre variables OAuth dans Render ;
3. attendre le redéploiement ;
4. tester les outils `youtube__upload_video` et `gdrive__upload_file` avec de petits fichiers ;
5. seulement ensuite envisager une intégration n8n si l’utilisateur la réactive.

Les fichiers générés par `video__generate_video` devront être envoyés vers YouTube ou Drive dans la même instance Render, car le stockage local est temporaire.

## Historique du diagnostic Render

Le premier déploiement avait échoué au démarrage parce que `MCP_SECRET_TOKEN` était absent. Le commit `5c45e95` a corrigé ce comportement : `/health` reste disponible et les routes MCP répondent `401` tant que le secret n’est pas configuré.

Après la configuration du secret, `/mcp` fonctionnait. Claude Web envoyait cependant `POST /` et recevait `404`. Le commit `3f130f6` a ajouté l’alias racine protégé. Le déploiement de ce commit est maintenant en production.

Les notes détaillées du diagnostic sont dans [diagnostic-notes.md](diagnostic-notes.md).
