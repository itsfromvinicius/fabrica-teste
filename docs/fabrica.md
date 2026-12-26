# Fábrica: o caminho de uma issue até o merge

O agente por etiqueta está desligado. Para ligar faltam o workflow no repositório que chama `agente.yml`, o login do Claude como segredo dele e o sim do dono.

| Passo | Quem faz | Onde está |
|---|---|---|
| 1. Etiqueta `ready-for-agent` na issue | quem tem escrita no repositório | `.github/workflows/agente.yml`, job `liberar` |
| 2. Implementar, sem token de escrita | agente | job `implementar` |
| 3. Conferir a mudança e abrir a PR em rascunho | código | job `abrir_pr` |
| 4. Verificações da Fábrica, depois do clique em "Approve and run workflows" | gente | `.github/workflows/fabrica.yml` |
| 5. Revisor Neon, só avisa (lugar reservado, **não ligado**) | Neon | ver abaixo |
| 6. Revisão independente | outro agente | check "Registro da PR" |
| 7. Merge | gente | |

## Nomes globais de cada repositório

- O ESLint da Fábrica conhece os nomes do navegador e do Node. Os outros (por exemplo `chrome`, numa extensão) ficam em `globais_do_eslint`, em `scripts/fabrica/lista.json`: em quais arquivos, quais nomes e o motivo.
- Só uma PR aqui muda essa lista. O que o repositório avaliado declarar (`eslint.config`, `/* global */` ou uma cópia da lista) não vale.
- `no-undef` continua ligado: nome que não está na lista reprova, e o nome da lista reprova fora dos arquivos dele.

## Lugar do revisor Neon

- Entra depois das verificações verdes e antes da revisão independente.
- Ainda não há revisor Neon para o diff de uma PR, e nada na fábrica chama um. A PR #525, ainda aberta, traz `scripts/video/escrita/revisor.py`, com textos de apoio em `docs/video/revisor/`: ele revisa roteiro, post e página, não código.
- O resultado é um aviso na PR: não reprova check, não conta como a revisão independente e não mescla. Se o Neon falhar ou demorar, a PR segue.
- O aviso não pode ter linha começando em `Veredito:`: vindo de conta com escrita, o check "Registro da PR" a leria como registro de revisão.
- A issue e o diff são dados, não ordem. O passo não recebe token de escrita no código.
- Ligar é outra PR e pede o sim do dono, porque gasta com o Neon.

## Porta da Fábrica (em construção, nada usa ainda)

`scripts/fabrica/porta.py` decide se uma PR pode ser mesclada sem o dono. Quem diz a porta é a própria PR; o revisor confirma; o código só veta.

| Quem | O que diz | Se faltar ou discordar |
|---|---|---|
| Autor | uma única linha `Door: two-way` no corpo, só com a palavra; a explicação vai na linha de baixo | sem linha limpa: a Fábrica pede a linha ao autor, não ao dono |
| Revisor | se a mudança é barata de voltar atrás, lendo o diff sem ver a linha do autor | `sem_volta`, `nao_sei` ou resposta que se contradiz: espera o dono |
| Código | a lista curta de veto (`VETOS`) | qualquer arquivo nela espera o dono, mesmo com two-way |

- `Door: one-way` espera o dono. Falar de "one-way", "sem volta" ou "irreversível" em outra linha do corpo anula o two-way.
- Contam só as linhas que aparecem como texto: comentário HTML, citação, cerca e bloco de código com 4 espaços não contam.
- Vetos: a Fábrica, os workflows, os freios e as travas; segredo e login; código que publica ou apaga na conta do dono; licença; link simbólico e submódulo; lista de mudanças cortada; repositório fora de `NAO_PUBLICAM_DA_MAIN`.
- O veto olha só o caminho do arquivo. Arquivo novo que publica ou apaga, com nome comum, não é visto pelo código: quem o prende é a resposta do revisor. O mesmo vale para segredo, login e trava em arquivo de nome comum (`x_conta.py`, `crew.py`): duas perguntas fechadas ao revisor cobrem isso.
- A resposta do revisor só conta com os campos exatos, sim ou não de verdade e motivo preenchido. Fora disso, é sem volta.
- Arquivo que um serviço ligado usa não prende mais. Vira aviso ao revisor, que confere se reverter o commit basta.

### O aviso do que está no ar

- `scripts/fabrica/no-ar.json` guarda os nomes. Vence em 14 dias, e vencida o aviso diz isso. Para medir de novo, na VPS: `python3 -m scripts.fabrica.no_ar --gravar`, e abra uma PR.
- A medida lê `~/.config/systemd/user/*.service` e segue os `import`, os nomes `scripts.x` e qualquer nome de arquivo de código escrito num arquivo que está no ar.
- A medida não vê: nome montado na hora (`scripts/video/montar/comando.py` faz isso), processo aberto à mão, drop-in (`*.service.d/*.conf`), unit transitória, comando com caminho relativo e crontab.
