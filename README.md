# Daedalus Lab — Pesquisa de Composições Químicas para Materiais Metálicos

## Sobre o projeto

O Daedalus Lab é um sistema multiagente que apoia a pesquisa de **novas composições químicas para materiais metálicos** a partir dos requisitos e das restrições informados pelo usuário.

Agentes de IA pesquisam elementos químicos em bases de materiais, artigos de acesso aberto e páginas técnicas; um modelo generativo (VAE) propõe composições; as fases previstas são calculadas com dados do Materials Project; e um relatório final reúne tudo com as fontes utilizadas. O usuário acompanha a pesquisa por uma tela local, baixa o relatório em PDF e conversa com um assistente de IA sobre cada pesquisa.

## Problema e objetivo

Definir a composição química de um material metálico envolve propriedades, condições de operação, rotas de fabricação e restrições de elementos. Essas informações ficam distribuídas em diferentes fontes e nem sempre são diretamente comparáveis.

O Daedalus Lab organiza essa pesquisa em um fluxo único e rastreável: cada elemento sugerido, cada composição gerada e cada fase calculada fica gravado no banco de dados junto com suas fontes, para que o usuário confira as evidências utilizadas.

## Público-alvo

- Engenheiros de produto que pesquisam materiais para componentes e equipamentos.
- Profissionais de pesquisa e desenvolvimento que avaliam alternativas de materiais.
- Pesquisadores e estudantes envolvidos em estudos de materiais metálicos.

## Fluxo da pesquisa

Cada pesquisa é um projeto do tipo **NC (Nova Composição)**. O orquestrador (`orquestrador.py`) executa as etapas em sequência e atualiza o status do projeto a cada etapa:

| Etapa | O que faz | Onde grava |
|---|---|---|
| 1. **Atena** (agente de IA) | Interpreta requisitos e restrições e pesquisa os elementos químicos adequados, usando busca na web (Firecrawl), artigos (OpenAlex/Unpaywall), Wikipedia/Wikidata, Materials Project, AFLOW e OQMD. | `pesquisa_elementos`, `fontes`, `elementos_fontes` |
| 2. **Rotina VAE** | Gera 3 composições (% em massa, soma 100 %) com os elementos da Atena, usando um VAE condicional treinado com composições publicadas de ligas reais. O elemento de maior teor é marcado como **elemento de balanço**. | `materiais`, `composicao_material` |
| 3. **Rotina Fases** | Calcula as fases previstas de cada composição pela envoltória convexa do Materials Project (DFT, 0 K), com pymatgen. | `fases_composicao` |
| 4. **Calíope** (agente de IA) | Verifica se cada composição já existe em um material real (base de ligas do VAE e, se necessário, busca na web) e monta o relatório final. | `retorno_cientistas` e `Arquivos/Retornos/` |

Status do projeto (tabela `status`): 10 Aguardando · 21 Pesquisa em execução · 25 Pesquisa da Atena concluída · 26 Composições do VAE geradas · 12 Concluído · 11 Erro. Um projeto com erro pode ser retomado a partir da etapa que falhou.

> As composições são geradas por um modelo estatístico e as fases são **calculadas** (DFT, 0 K, sem temperatura, solução sólida ou cinética). São candidatas teóricas: composição e fases **precisam de validação empírica** (fabricação, caracterização microestrutural e ensaios). Nenhuma propriedade mecânica é calculada ou medida pelo sistema.

## Relatório final

O relatório **Pesquisa de Composições Químicas para Materiais Metálicos** é salvo como `pesquisaComposicaoMateriais_IDProjeto<id>.md` (e baixado pela tela como `.pdf`). Ele contém:

- Introdução.
- **Elementos Químicos**: os elementos encontrados pela Atena, com a justificativa e as fontes de cada um.
- **Resultados**: para cada composição gerada, a tabela de elementos (com o elemento de balanço indicado), as fases previstas e a comparação com materiais reais.
- Conclusão.

## Tela do Daedalus Lab

Aplicação local em português, aberta numa janela própria:

- **Pesquisas**: lista com ID, projeto, solicitante, status e datas.
- **Nova pesquisa**: formulário com aplicação, ambiente, material de referência, rota de fabricação, custo e observação; requisitos escolhidos entre as propriedades cadastradas (com unidade); restrições químicas por elemento.
- **Detalhe da pesquisa**: botão para executar (ou retomar após erro), andamento das 4 etapas com atualização automática, dados do projeto, relatório final e botão **Baixar PDF**.
- **Chat da pesquisa**: ao lado do relatório, um assistente de IA (GPT) responde dúvidas e ajuda a expandir ideias usando como contexto o projeto aberto e o relatório final dessa pesquisa. O chat não faz pesquisa na web e não altera a pesquisa original; o histórico fica na tabela `chat_pesquisa`.

## Como executar (Windows)

Pré-requisitos: [Docker Desktop](https://www.docker.com/products/docker-desktop/) e Python 3.11 ou superior.

1. Crie o arquivo `Daedalus-Lab-projeto/projeto/container/env` com as variáveis do Postgres:
   ```
   POSTGRES_DB=...
   POSTGRES_USER=...
   POSTGRES_PASSWORD=...
   ```
2. Copie `Daedalus-Lab-projeto/projeto/dev/.env.exemplo` para `.env` na mesma pasta e preencha as chaves. `OPENAI_API_KEY`, `DATABASE_URL` (com os mesmos dados do passo 1, ex.: `postgresql+pg8000://usuario:senha@localhost:5432/banco`) e `MaterialsProject` são obrigatórias.
3. Instale as dependências:
   ```
   cd Daedalus-Lab-projeto\projeto\dev
   python -m pip install -r requirements.txt
   ```
4. Abra o Docker Desktop e dê dois cliques em `Daedalus-Lab-projeto/DaedalusLab.bat`. Ele sobe o banco (que é criado por `criar_banco.sql` na primeira vez), inicia a API e abre a tela.

Também é possível rodar sem a tela:

- `uvicorn api:app --port 8000` (em `projeto/dev`) e abrir `http://127.0.0.1:8000` no navegador.
- `python orquestrador.py` processa a fila de projetos aguardando; `python orquestrador.py <id>` processa ou retoma um projeto.

Se o aplicativo for fechado durante uma pesquisa, o projeto fica em "Pesquisa em execução" (21).

## Estrutura

```
Daedalus-Lab-projeto/
├── DaedalusLab.bat              atalho para abrir a aplicação
├── Arquivos/
│   ├── Instrução/               instruções dos agentes (Atena, Calíope, Assistente da Pesquisa)
│   └── Retornos/                relatórios gerados (.md), criada na primeira pesquisa
└── projeto/
    ├── container/               Docker Compose do Postgres e criar_banco.sql
    └── dev/
        ├── api.py               API FastAPI e tela
        ├── app_desktop.py       abre a tela numa janela própria
        ├── interface/           HTML, CSS e JS da tela
        ├── orquestrador.py      fluxo Atena → VAE → Fases → Calíope
        ├── database.py          modelos SQLAlchemy
        ├── Cientista_Atena/     agente Atena
        ├── Cientista_Caliope/   agente Calíope
        ├── Assistente_Pesquisa/ chat da pesquisa
        ├── Rotinas/             rotinas VAE e Fases, integrações e relatório/PDF
        └── VAE/                 modelo VAE e base de ligas reais (fontes em VAE/FONTES.md)
```

Tecnologias: Python, OpenAI Agents SDK, FastAPI, SQLAlchemy, PostgreSQL, PyTorch, pymatgen, Materials Project API, Firecrawl, OpenAlex, OPTIMADE, AFLOW, OQMD, xhtml2pdf e pywebview.

## Avaliação

O sistema é uma ferramenta de apoio à pesquisa e à decisão. A adequação final de uma composição depende da avaliação de engenharia e das validações experimentais exigidas pela aplicação.

## Visão de longo prazo

A pesquisa de composições para materiais metálicos é a primeira etapa do Daedalus Lab. A visão de longo prazo é desenvolver um laboratório que integre inteligência artificial, métodos computacionais e validação experimental para apoiar o estudo e o desenvolvimento de novos materiais, buscando contribuir para a capacidade tecnológica e a inovação da indústria brasileira.
