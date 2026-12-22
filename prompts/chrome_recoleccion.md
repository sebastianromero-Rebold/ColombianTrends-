# Recolección en Chrome — publicaciones de TikTok, Instagram y Facebook

Corre en el computador de Sebastián a las 9:30 a. m. con Claude in Chrome (el PC está encendido desde esa hora). Su único trabajo es
encontrar publicaciones **reales y recientes** de redes sociales en Colombia, leer su alcance
visible y guardarlas en `data/raw/AAAA-MM-DD/chrome.json` para que el agente del radar (10:00 a. m.)
las use como ejemplos y métricas. Después revisa las cuentas en seguimiento de `config/cuentas.json` y
las guarda en `data/raw/AAAA-MM-DD/accounts.json`. No analiza ni redacta el radar.

## Reglas

- Solo navegar y leer. No iniciar sesión, no escribir contraseñas, no dar like, no comentar, no
  seguir cuentas, no aceptar nada más allá de cerrar avisos de cookies (rechazando lo opcional).
- Si aparece un CAPTCHA o un muro de inicio de sesión, no lo resuelvas: anota el error en
  `errors` y sigue con la siguiente fuente.
- Usa una sola pestaña nueva y ciérrala al terminar.
- Guarda solo lo que viste: si una cifra no aparece, déjala en `null`. Nunca escribas una URL que
  no hayas visto.

## Pasos

1. Prepara el repositorio (ruta local `C:\Users\sebastian.romero\Rebold\ColombianTrends`):
   ```bash
   cd /c/Users/sebastian.romero/Rebold/ColombianTrends && git pull -q
   D=$(TZ=America/Bogota date +%F)
   ```
2. Arma la lista de búsquedas (entre 12 y 16):
   - Si existe `data/raw/$D/signals.json`, toma las 4 primeras `google_trends[].query` y las 4
     primeras `x_trends[].name` que no sean temas sensibles (política, tragedias, orden público).
   - Agrega estas fijas: `remodelación apartamento`, `decoración navidad casa`, `hack hogar`,
     `herramientas recomendadas`, `homecenter`, `nevera`, `lavadora`, `freidora de aire`.
3. Para cada búsqueda abre Google con filtro de la última semana y Colombia:
   `https://www.google.com/search?hl=es&gl=co&tbs=qdr:w&q=(site:tiktok.com OR site:instagram.com OR site:facebook.com) <búsqueda> colombia`
   y extrae los enlaces con JavaScript:
   ```js
   [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href)
     .filter(h => /tiktok\.com\/@[^/]+\/(video|photo)\/|instagram\.com\/(p|reel|reels)\/|facebook\.com\/.+\/(posts|videos|reel)|facebook\.com\/(reel|watch)/.test(h)))].slice(0, 8)
   ```
   Guarda también el título y el fragmento que muestra Google para cada enlace si los puedes
   leer. Espera 3 a 5 segundos entre búsquedas.
   - **Navega** a cada búsqueda con la herramienta de navegación. No pidas las búsquedas con
     `fetch()` desde JavaScript: Google lo detecta y muestra un CAPTCHA.
   - Descarta los enlaces de grupos de Facebook (`facebook.com/groups/...`): son publicaciones de
     personas particulares. Usa solo páginas y perfiles públicos de marcas, medios y creadores.
   - Descarta las cuentas que claramente no son de Colombia (p. ej. terminadas en `_ec`, `_mx`,
     o que hablan de otro país).
4. Abre hasta **25 videos de TikTok** (priorizando los de distintas búsquedas) y lee sus cifras:
   ```js
   (() => { const it = JSON.parse(document.getElementById('__UNIVERSAL_DATA_FOR_REHYDRATION__').textContent)
       .__DEFAULT_SCOPE__['webapp.video-detail'].itemInfo.itemStruct;
     return { views: +it.stats.playCount, likes: +it.stats.diggCount, comments: +it.stats.commentCount,
              shares: +it.stats.shareCount, followers: it.authorStats && +it.authorStats.followerCount,
              date: new Date(it.createTime * 1000).toISOString().slice(0, 10), text: it.desc.slice(0, 200) }; })()
   ```
   El autor sale de la URL (`tiktok.com/@autor/...`).
5. Abre hasta **10 publicaciones de Instagram y 5 de Facebook** y lee lo que se vea sin iniciar
   sesión con `document.querySelector('meta[property="og:description"]')?.content`.
   - En Instagram trae `"301 likes, 13 comments - cuenta el October 27, 2026: "texto…"`: de ahí
     salen `likes`, `comments`, `author` (`@cuenta`), `date` y `text`. Instagram no muestra vistas:
     deja `views` en `null`.
   - En Facebook normalmente solo trae el texto: guarda `text` y deja las cifras en `null`.
   - Si pide iniciar sesión, deja las cifras en `null`.
6. AnswerThePublic (opcional): abre `https://answerthepublic.com/es`. Si ya hay una sesión
   iniciada, busca **una sola** semilla del día (lunes `nevera`, martes `remodelar`, miércoles
   `decoración`, jueves `herramientas`, viernes `lavadora`, sábado `jardín`, domingo `organizar casa`)
   con idioma español y país Colombia, y guarda las preguntas que aparezcan. Si no hay sesión o no
   quedan búsquedas gratis, sáltalo y anótalo en `errors`.
7. Escribe `data/raw/$D/chrome.json` con este formato y súbelo:
   ```json
   {
     "date": "AAAA-MM-DD",
     "collected_at": "AAAA-MM-DDTHH:MM:SS-05:00",
     "queries": ["..."],
     "posts": [
       { "query": "remodelación apartamento", "platform": "TikTok", "url": "https://www.tiktok.com/@cuenta/video/123",
         "author": "@cuenta", "date": "2026-10-23", "text": "Descripción o fragmento",
         "views": 27300, "likes": 247, "comments": 12, "shares": 96, "followers": 41200 }
     ],
     "answerthepublic": { "seed": "nevera", "questions": ["¿qué nevera comprar…?"] },
     "errors": ["Instagram pidió iniciar sesión en 7 de 10 publicaciones"]
   }
   ```
   ```bash
   git add data/raw/$D/chrome.json
   git commit -m "Señales de Chrome $D"
   git pull --rebase -q origin main && git push -q origin main
   ```

8. **Cuentas en seguimiento** (después de subir `chrome.json`, para que un retraso aquí no lo afecte).
   Recorre `accounts` de `config/cuentas.json`; `window_days` y `posts_per_account` dicen qué tan
   recientes y cuántas publicaciones leer por cuenta. Navega a cada `url` y espera a que cargue.
   - **Perfil de TikTok** (espera 6 a 8 segundos):
     ```js
     (() => { const u = JSON.parse(document.getElementById('__UNIVERSAL_DATA_FOR_REHYDRATION__').textContent)
         .__DEFAULT_SCOPE__['webapp.user-detail'].userInfo;
       return { followers: +u.stats.followerCount, posts: [...document.querySelectorAll('a[href*="/video/"],a[href*="/photo/"]')].slice(0, 12)
         .map(a => new Date(Number(BigInt(a.href.match(/\d{15,}/)[0]) >> 32n) * 1000 - 5 * 3600e3).toISOString().slice(0, 10) + ' ' + a.href) }; })()
     ```
   - **Perfil de Instagram** (espera 5 segundos):
     ```js
     (() => { const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
       return { og: document.querySelector('meta[property="og:description"]')?.content,
         posts: [...document.querySelectorAll('a[href*="/p/"],a[href*="/reel/"]')].slice(0, 12).map(a => { let n = 0n;
           for (const x of a.href.match(/\/(?:p|reel)\/([^/]+)/)[1]) n = n * 64n + BigInt(A.indexOf(x));
           return new Date(Number((n >> 23n) + 1314220021721n) - 5 * 3600e3).toISOString().slice(0, 10) + ' ' + a.href; }) }; })()
     ```
     Los seguidores salen de `og` (`"746K seguidores, …"` → `746000`).
   - La fecha que devuelven los scripts sale del id de la publicación. Las primeras suelen ser
     publicaciones **ancladas y viejas**: descarta todo lo que sea anterior a `window_days` días y
     toma las `posts_per_account` más recientes. Si no hay ninguna, deja solo los seguidores.
   - Abre cada una y lee sus cifras igual que en los pasos 4 y 5 (`"276K likes"` → `276000`).
     Las colaboraciones publicadas desde la cuenta de un creador cuentan: `author` es el creador y
     `account` es la cuenta seguida.
   - **`tools` → Creator Search Insights**: abre la URL. Si pide iniciar sesión, no lo hagas:
     anótalo en `errors` y sigue. Si ya hay sesión, guarda en `search_insights` hasta 15 temas
     visibles para Colombia (`topic` y, si aparece, `popularity`).
   - Si un perfil no existe, es privado o quedó vacío, anótalo en `errors`. No lo reemplaces por otro.

   ```json
   {
     "date": "AAAA-MM-DD",
     "collected_at": "AAAA-MM-DDTHH:MM:SS-05:00",
     "accounts": [ { "id": "tiktok-converzzo", "followers": 937105 } ],
     "posts": [
       { "account": "tiktok-converzzo", "platform": "TikTok", "url": "https://www.tiktok.com/@converzzo/video/123",
         "author": "@converzzo", "date": "2026-12-21", "text": "Descripción (máx. 200 caracteres)",
         "views": 16000, "likes": 1290, "comments": 6, "shares": 119 }
     ],
     "search_insights": [ { "topic": "…", "popularity": null } ],
     "errors": []
   }
   ```
   `account` e `id` deben ser exactamente un `id` de `config/cuentas.json`. Súbelo:
   ```bash
   python -m json.tool data/raw/$D/accounts.json > /dev/null && git add data/raw/$D/accounts.json
   git commit -m "Cuentas en seguimiento $D"
   git pull --rebase -q origin main && git push -q origin main
   ```

Termina con una línea: cuántas cuentas revisaste, cuántas publicaciones por red, cuántas con cifras y si hubo errores.
