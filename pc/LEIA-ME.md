# Baixador de GIFs: versão para computador

A mesma tela do site, rodando no seu computador. Baixa:

- **Twitter / X:** GIFs e vídeos em MP4, ou convertidos para .gif.
- **YouTube:** vídeo em MP4 (até 1080p) ou só o áudio (M4A), com progresso e botão de cancelar.

Os arquivos do YouTube vão para **Downloads / Baixador de GIFs**.

## Como abrir

Precisa do **Python 3.10 ou mais novo** (https://www.python.org/downloads/).
No Windows, marque **"Add python.exe to PATH"** na instalação.

| Sistema | O que fazer |
|---|---|
| Windows | Dois cliques em `iniciar.bat` |
| Mac | Dois cliques em `iniciar.command` (na 1ª vez: botão direito → Abrir) |
| Linux | `bash iniciar.sh` no terminal (Ubuntu/Debian: antes, `sudo apt install python3-venv`) |

Na primeira vez ele instala tudo sozinho (yt-dlp, Deno e ffmpeg), o que leva 1 ou 2 minutos.
Depois abre o navegador em **http://127.0.0.1:8000**. Para fechar, feche a janela preta do terminal.

Cada vez que você abre, o yt-dlp é atualizado. Isso importa porque o YouTube muda com frequência.

## Como funciona (para o trabalho)

```
Navegador (web/index.html)
  ├─ Twitter / X → API pública do FxTwitter → vídeo direto do servidor do Twitter
  └─ YouTube     → servidor.py (só no seu computador, porta 8000)
                     └─ yt-dlp  ─┬─ Deno: resolve os desafios JavaScript do YouTube
                                 └─ ffmpeg: junta o vídeo e o áudio num MP4
```

- `servidor.py` usa só a biblioteca padrão do Python (`http.server`) mais o yt-dlp.
  Rotas: `POST /api/yt/info`, `POST /api/yt/baixar`, `GET /api/yt/status`,
  `POST /api/yt/cancelar`, `GET /api/yt/arquivo` e `POST /api/abrir-pasta`.
- Cada download roda numa *thread* separada. A página consulta o andamento a cada meio segundo.
- **Segurança:** o servidor só escuta em `127.0.0.1` (outros computadores da rede não acessam),
  recusa pedidos com outro `Host` e só aceita POST em JSON. Assim, um site malicioso aberto
  no navegador não consegue mandar o servidor baixar nada.
- **Por que não é um site público:** o YouTube bloqueia downloads vindos de servidores na nuvem
  ("confirme que você não é um robô"). Rodando no seu computador, o pedido sai da sua internet.

## Avisos

- Os termos de uso do YouTube não permitem baixar vídeos, exceto onde o próprio YouTube oferece
  o botão de download. Para testar e apresentar, use vídeos seus ou com licença Creative Commons.
  Por exemplo, o curta "Big Buck Bunny", da Blender Foundation (CC BY): https://www.youtube.com/watch?v=aqz-KE-bpKQ
- Vídeos privados, só para membros ou com restrição de idade não baixam (precisariam de login).
- A porta pode ser trocada com a variável `PORTA`, e a pasta de destino com `PASTA_DOWNLOADS`.
