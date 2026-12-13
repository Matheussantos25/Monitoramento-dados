# Solem no Cloudflare Pages

Endereço principal em https://solem-corpo-mente.pages.dev/ e versão anterior em https://monitoramento-dados.streamlit.app/.

## Arquitetura

- A entrada React usa o SDK do Supabase e a preferência de lembrar acesso. A prévia de hoje lê água, refeições e estimativas já gravadas enquanto o aplicativo completo inicializa.
- Os módulos Python são empacotados a partir dos mesmos arquivos do app de origem. O stlite executa o código no navegador em um worker Pyodide. A primeira entrada depende do download de pacotes externos e do desempenho do dispositivo. Não há servidor Streamlit neste fluxo.
- A sessão de longa duração fica com o SDK. O worker Python recebe o acesso de curta duração em memória. A API valida a identidade pelo serviço Auth, e cada consulta usa o JWT do próprio usuário e as políticas existentes do Supabase. A tabela histórica continua reservada para a conta preservada. Não aplicar migrações SQL.
- O Pages executa o módulo de servidor apenas em /api/*. As rotas validam a sessão e permitem consultas ao dicionário e Wikimedia. Os clipes e prompts originais ficam em um pacote cifrado com chave específica da compilação, liberada para a conta preservada. O banco e os PDFs privados continuam no Supabase.
- O gravador usa Whisper no navegador. Ele precisa de permissão para o microfone e baixa os pesos do modelo sob demanda. A captura de áudio não é enviada a um serviço de transcrição.
- O novo domínio possui armazenamento de sessão próprio. Novos usuários confirmam o e-mail no fluxo do Supabase e podem voltar ao Pages para entrar. A configuração de redirecionamentos do projeto permanece intacta.

## Gerar, testar e publicar

Use Node 24 e Python 3.12 com pytest. Em pages, execute os comandos abaixo. A variável PYTHON pode indicar o executável local. A compilação aceita SUPABASE_URL e SUPABASE_PUBLISHABLE_KEY do ambiente ou as duas propriedades públicas da configuração Android local. Nunca use chave administrativa.

```sh
npm ci --ignore-scripts
npm run build
npm test
python -m pytest tests/test_transport.py
npx wrangler pages dev dist --ip 127.0.0.1 --port 8530 --compatibility-date 2026-11-01
```

Para testar os módulos sem credenciais, instale o Streamlit no ambiente Python, execute `node build.mjs --demo` e depois `python tests/mock_server.py`. Abra http://127.0.0.1:8529/. O simulador guarda inclusões fictícias apenas em memória e não implementa a API inteira.

Publique **somente** via Pages com suporte a _worker.js. Nunca sirva a pasta dist com um servidor estático convencional, pois o arquivo do servidor inclui material de decifragem. Mantenha dist, .local e as configurações locais fora do Git. Esta publicação usa Direct Upload. Novos commits por si só não atualizam o Pages.

```sh
npx wrangler login --scopes account:read user:read pages:write
npx wrangler pages deploy dist --project-name solem-corpo-mente --branch main
```

Na verificação pós-publicação, confirme que a raiz serve a nova interface e que /api/session e /api/lookup sem credenciais devolvem 401. Use o login do titular para verificar os registros sem gravar. Verifique o fluxo de criação de conta e as permissões de voz, tela cheia e GPS em dispositivos reais antes de retirar a versão anterior.
