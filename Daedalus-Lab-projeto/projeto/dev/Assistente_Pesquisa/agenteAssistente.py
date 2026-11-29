"""Assistente da Pesquisa: chat da tela para tirar dúvidas e expandir ideias sobre uma pesquisa já concluída.

O contexto é sempre a pesquisa aberta na tela: dados do projeto, requisitos, restrições e o relatório final
da Calíope. Não usa ferramentas (sem custo de Firecrawl); o histórico fica na tabela chat_pesquisa.
"""
from agents import Agent, RunConfig, Runner
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import ChatPesquisa, engine
from Rotinas.configuracao import carregar_instrucao
from Rotinas.dados_prompt import dados_projeto, em_json, requisitos_projeto, restricoes_projeto
from Rotinas.execucao_agentes import NOME_FLUXO

MODELO = "gpt-6.1-sol"
MAX_TURNOS = 3
MAX_HISTORICO = 20  # mensagens anteriores enviadas ao modelo
USUARIO, ASSISTENTE = "usuario", "assistente"

assistente = Agent(
    name="Assistente da Pesquisa",
    instructions=carregar_instrucao("instrucao_assistente_pesquisa.md"),
    model=MODELO,
)


def historico(id_projeto: int) -> list[dict]:
    with Session(engine) as session:
        linhas = session.execute(
            select(ChatPesquisa).where(ChatPesquisa.id_projeto == id_projeto).order_by(ChatPesquisa.id_chat)
        ).scalars().all()
    return [{"id_chat": m.id_chat, "ds_papel": m.ds_papel, "ds_mensagem": m.ds_mensagem, "dt_criacao": m.dt_criacao}
            for m in linhas]


def _gravar(id_projeto: int, papel: str, mensagem: str) -> None:
    with Session(engine) as session:
        with session.begin():
            session.add(ChatPesquisa(id_projeto=id_projeto, ds_papel=papel, ds_mensagem=mensagem))


def _contexto(id_projeto: int, relatorio: str) -> str:
    return "\n\n".join([
        f"# Pesquisa aberta na tela (ID do projeto: {id_projeto})",
        "## Projeto (tabela projeto)", em_json(dados_projeto(id_projeto)),
        "## Requisitos de propriedades", em_json(requisitos_projeto(id_projeto)),
        "## Restrições químicas", em_json(restricoes_projeto(id_projeto)),
        "## Relatório final da pesquisa", relatorio,
    ])


def responder(id_projeto: int, relatorio: str, mensagem: str) -> str:
    """Responde à mensagem do usuário com a pesquisa aberta como contexto e grava as duas mensagens."""
    anteriores = historico(id_projeto)[-MAX_HISTORICO:]
    entrada = [{"role": "user" if m["ds_papel"] == USUARIO else "assistant", "content": m["ds_mensagem"]}
               for m in anteriores]
    entrada.append({"role": "user", "content": mensagem})
    agente = assistente.clone(instructions=f"{assistente.instructions}\n\n{_contexto(id_projeto, relatorio)}")
    configuracao = RunConfig(workflow_name=f"{NOME_FLUXO} - {assistente.name}", group_id=f"projeto-{id_projeto}",
                             trace_metadata={"id_projeto": str(id_projeto), "agente": assistente.name})
    resposta = str(Runner.run_sync(agente, entrada, max_turns=MAX_TURNOS, run_config=configuracao).final_output)
    _gravar(id_projeto, USUARIO, mensagem)
    _gravar(id_projeto, ASSISTENTE, resposta)
    return resposta
