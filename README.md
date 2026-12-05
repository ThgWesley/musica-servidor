# musica-servidor — yt-dlp pro Musica-App

Servidor pequeno (Python + FastAPI) que busca e toca áudio do YouTube com
yt-dlp. Testado em 05/12/2026: busca "Resenha 011" voltou resultados e
`/stream?id=wK_FNUF65Ns` devolveu áudio WebM de verdade (206, Range ok).

## Por que ele resolve o que o Piped não resolve
A URL de áudio do YouTube é amarrada ao IP de quem resolveu. O Piped e o
Invidious devolvem a URL direta, e o celular (IP diferente) não consegue
tocar. Aqui o servidor **proxya o áudio**: ele baixa do googlevideo e
repassa os bytes pro app, com suporte a avançar/voltar (Range).

## Endpoints
- `GET /` — saúde: `{"ok": true}`
- `GET /search?q=Resenha%20011&limit=10` — `{"items": [{id, title, artist, img, duration}]}`
- `GET /stream?id=wK_FNUF65Ns` — áudio (webm/opus), aceita `Range`

## Como colocar no ar (grátis, Render)
1. Cria uma conta em render.com e um repositório no GitHub com estes
   arquivos (`server.py`, `requirements.txt`, `Dockerfile`, `render.yaml`).
2. No Render: New → Web Service → conecta o repositório → ele usa o
   `Dockerfile` sozinho. Plano Free.
3. Espera o deploy terminar e abre `https://SEU-NOME.onrender.com/` — tem
   que aparecer `{"ok": true}`.
4. No app, abre `js/api.js` e cola a URL em `server:` (1ª linha do `Api`).
   Ex.: `server: 'https://musica-servidor.onrender.com'`
5. Reinstala/substitui o app no Spck. Pronto: busca e áudio passam a vir
   do seu servidor, com Piped/Invidious como reserva se ele cair.

Avisos honestos:
- Plano Free do Render **dorme** sem uso: a 1ª música depois de um tempo
  parado pode demorar ~50s pra começar. Depois fica rápido.
- IP de servidor grátis também pode ser bloqueado pelo YouTube de vez em
  quando. Se isso acontecer, o app cai pro Piped/Invidious sozinho. A
  forma mais estável é rodar em casa (PC, Raspberry ou celular velho),
  com IP residencial.
- Uso pessoal. Não abre o servidor pra muita gente: banda e bloqueio.

## Rodar em casa / no PC
```
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```
Aí a URL é `http://IP-DO-PC:8000` (só funciona na mesma Wi-Fi, a menos
que libere a porta no roteador).
