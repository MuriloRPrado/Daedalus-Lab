"""API e tela do Daedalus Lab (FastAPI).

Rodar:  python app_desktop.py   (abre a janela)   ou   uvicorn api:app --port 8000   (abre no navegador)
"""
import Rotinas.configuracao  # noqa: F401  (carrega .env antes dos demais módulos)
import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import orquestrador
from Assistente_Pesquisa import agenteAssistente
from Cientista_Caliope.agenteCaliopeComparacao import caliope_comparacao
from database import (ChatPesquisa, ElementoProjeto, Projeto, ProjetoRequisitos, Propriedade, RetornoCientista, Status, engine)
from Rotinas.composicoes_vae import NM_ROTINA as NM_ROTINA_VAE
from Rotinas.dados_prompt import dados_projeto, requisitos_projeto, restricoes_projeto
from Rotinas.exportar_retorno import nome_arquivo_retorno
from Rotinas.fases_composicoes import NM_ROTINA as NM_ROTINA_FASES
from Rotinas.relatorio_pdf import em_html, gerar_pdf, texto_html

PASTA_INTERFACE = Path(__file__).resolve().parent / "interface"
ETAPAS = [("Atena", "Pesquisa de elementos (Atena)"), (NM_ROTINA_VAE, "Composições (Rotina VAE)"),
          (NM_ROTINA_FASES, "Fases previstas (Rotina Fases)"), (caliope_comparacao.name, "Comparação e relatório (Calíope)")]
ESPERA_BANCO_S = 60  # segundos aguardando o Postgres do Docker subir
STATUS_EXECUTAVEIS = (orquestrador.STATUS_AGUARDANDO, orquestrador.STATUS_ERRO)



@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    """Cria a tabela chat_pesquisa em bancos criados antes da tela (mesma definição de Rotinas/tabela_chat_pesquisa.sql)."""
    for tentativa in range(ESPERA_BANCO_S):
        try:
            ChatPesquisa.__table__.create(engine, checkfirst=True)
            break
        except OperationalError:
            if tentativa == ESPERA_BANCO_S - 1:
                raise
            logging.info("Aguardando o banco de dados aceitar conexões...")
            time.sleep(1)
    yield


app = FastAPI(title="Daedalus Lab", lifespan=ciclo_de_vida)


_em_execucao: set[int] = set()
_trava = threading.Lock()


class Requisito(BaseModel):
    id_propriedade: int
    ds_descricao: str = Field(min_length=1)


class Restricao(BaseModel):
    nm_sigla_elemento: str = Field(min_length=1, max_length=50)
    ds_restricao: str = Field(min_length=1)


class NovoProjeto(BaseModel):
    nm_projeto: str = Field(min_length=1, max_length=255)
    nm_usuario_solicitante: str = Field(min_length=1, max_length=255)
    ds_aplicacao: str = Field(min_length=1)
    ds_ambiente: str | None = None
    nm_material_ref: str | None = Field(None, max_length=255)
    ds_rota_fabricacao: str | None = Field(None, max_length=255)
    ds_custo: str | None = Field(None, max_length=100)
    ds_observacao: str | None = None
    requisitos: list[Requisito] = []
    restricoes: list[Restricao] = []


class MensagemChat(BaseModel):
    mensagem: str = Field(min_length=1, max_length=4000)


def _vazio(valor: str | None) -> str | None:
    return valor.strip() or None if isinstance(valor, str) else valor


def _relatorio_final(id_projeto: int) -> dict | None:
    with Session(engine) as session:
        linha = session.execute(
            select(RetornoCientista.id_ret_cientistas, RetornoCientista.ds_retorno, RetornoCientista.dt_criacao)
            .where(RetornoCientista.id_projeto == id_projeto, RetornoCientista.nm_agente == caliope_comparacao.name)
            .order_by(RetornoCientista.id_ret_cientistas.desc()).limit(1)
        ).mappings().one_or_none()
    return dict(linha) if linha else None


def _obrigar_projeto(id_projeto: int) -> dict:
    try:
        return dados_projeto(id_projeto)
    except ValueError as erro:
        raise HTTPException(404, str(erro)) from erro


@app.get("/api/propriedades")
def listar_propriedades():
    with Session(engine) as session:
        linhas = session.execute(
            select(Propriedade.id_propriedade, Propriedade.nm_propriedade, Propriedade.nm_categoria_prop,
                   Propriedade.ds_unidade).order_by(Propriedade.nm_categoria_prop, Propriedade.nm_propriedade)
        ).mappings().all()
    return [dict(linha) for linha in linhas]


@app.get("/api/projetos")
def listar_projetos():
    with Session(engine) as session:
        linhas = session.execute(
            select(Projeto.id_projeto, Projeto.nm_projeto, Projeto.nm_usuario_solicitante, Projeto.nm_tp_sigla,
                   Projeto.cd_status, Status.nm_status, Projeto.dt_criacao, Projeto.dt_atualizacao,
                   Projeto.dt_conclusao)
            .outerjoin(Status, Status.cd_status == Projeto.cd_status).order_by(Projeto.id_projeto.desc())
        ).mappings().all()
    return [{**dict(linha), "em_execucao": linha["id_projeto"] in _em_execucao} for linha in linhas]


@app.post("/api/projetos", status_code=201)
def criar_projeto(dados: NovoProjeto):
    with Session(engine) as session:
        with session.begin():
            propriedades = {p.id_propriedade: p for p in session.execute(select(Propriedade)).scalars()}
            for r in dados.requisitos:
                if r.id_propriedade not in propriedades:
                    raise HTTPException(422, f"Propriedade {r.id_propriedade} não existe.")
            projeto = Projeto(
                nm_projeto=dados.nm_projeto.strip(), nm_usuario_solicitante=dados.nm_usuario_solicitante.strip(),
                nm_tp_sigla="NC", ds_aplicacao=dados.ds_aplicacao.strip(), ds_ambiente=_vazio(dados.ds_ambiente),
                nm_material_ref=_vazio(dados.nm_material_ref), ds_rota_fabricacao=_vazio(dados.ds_rota_fabricacao),
                ds_custo=_vazio(dados.ds_custo), ds_observacao=_vazio(dados.ds_observacao),
                cd_status=orquestrador.STATUS_AGUARDANDO, dt_atualizacao=func.now())
            session.add(projeto)
            session.flush()
            for r in dados.requisitos:
                p = propriedades[r.id_propriedade]
                session.add(ProjetoRequisitos(id_projeto=projeto.id_projeto, id_propriedade=p.id_propriedade,
                                              nm_propriedade=p.nm_propriedade, ds_unidade=p.ds_unidade,
                                              ds_descricao=r.ds_descricao.strip()))
            for r in dados.restricoes:
                session.add(ElementoProjeto(id_projeto=projeto.id_projeto, nm_sigla_elemento=r.nm_sigla_elemento.strip(),
                                            ds_restricao=r.ds_restricao.strip()))
            id_projeto = projeto.id_projeto
    return {"id_projeto": id_projeto}


@app.get("/api/projetos/{id_projeto}")
def detalhar_projeto(id_projeto: int):
    projeto = _obrigar_projeto(id_projeto)
    with Session(engine) as session:
        projeto["nm_status"] = session.execute(
            select(Status.nm_status).where(Status.cd_status == projeto["cd_status"])).scalar()
        projeto.update(session.execute(
            select(Projeto.dt_criacao, Projeto.dt_atualizacao, Projeto.dt_conclusao)
            .where(Projeto.id_projeto == id_projeto)).mappings().one())
        agentes = set(session.execute(
            select(RetornoCientista.nm_agente).where(RetornoCientista.id_projeto == id_projeto)).scalars())
    relatorio = _relatorio_final(id_projeto)
    return {
        "projeto": projeto,
        "requisitos": requisitos_projeto(id_projeto),
        "restricoes": restricoes_projeto(id_projeto),
        "etapas": [{"nm_agente": nome, "ds_etapa": rotulo, "concluida": nome in agentes} for nome, rotulo in ETAPAS],
        "em_execucao": id_projeto in _em_execucao,
        "pode_executar": projeto["nm_tp_sigla"] == "NC" and projeto["cd_status"] in STATUS_EXECUTAVEIS
                         and id_projeto not in _em_execucao,
        "relatorio_html": em_html(relatorio["ds_retorno"]) if relatorio else None,
        "nm_arquivo_pdf": nome_arquivo_retorno(id_projeto).removesuffix(".md") + ".pdf",
    }


def _executar(id_projeto: int):
    try:
        orquestrador.iniciar(id_projeto)
    except Exception:
        logging.exception("Falha na pesquisa do projeto %s", id_projeto)
    finally:
        with _trava:
            _em_execucao.discard(id_projeto)


@app.post("/api/projetos/{id_projeto}/executar", status_code=202)
def executar_pesquisa(id_projeto: int):
    projeto = _obrigar_projeto(id_projeto)
    if projeto["nm_tp_sigla"] != "NC" or projeto["cd_status"] not in STATUS_EXECUTAVEIS:
        raise HTTPException(409, orquestrador.motivo_indisponivel(id_projeto))
    with _trava:
        if id_projeto in _em_execucao:
            raise HTTPException(409, "A pesquisa deste projeto já está em execução.")
        _em_execucao.add(id_projeto)
    threading.Thread(target=_executar, args=(id_projeto,), daemon=True).start()
    return {"id_projeto": id_projeto, "mensagem": "Pesquisa iniciada."}


@app.get("/api/projetos/{id_projeto}/relatorio.pdf")
def baixar_pdf(id_projeto: int):
    _obrigar_projeto(id_projeto)
    relatorio = _relatorio_final(id_projeto)
    if relatorio is None:
        raise HTTPException(404, "A pesquisa deste projeto ainda não tem relatório final.")
    nome = nome_arquivo_retorno(id_projeto).removesuffix(".md") + ".pdf"
    return Response(gerar_pdf(relatorio["ds_retorno"]), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@app.get("/api/projetos/{id_projeto}/chat")
def listar_chat(id_projeto: int):
    _obrigar_projeto(id_projeto)
    return [{**m, "html": em_html(m["ds_mensagem"]) if m["ds_papel"] == agenteAssistente.ASSISTENTE
             else texto_html(m["ds_mensagem"])} for m in agenteAssistente.historico(id_projeto)]


@app.post("/api/projetos/{id_projeto}/chat")
def enviar_chat(id_projeto: int, dados: MensagemChat):
    _obrigar_projeto(id_projeto)
    relatorio = _relatorio_final(id_projeto)
    if relatorio is None:
        raise HTTPException(409, "O chat fica disponível depois que a pesquisa gera o relatório final.")
    try:
        resposta = agenteAssistente.responder(id_projeto, relatorio["ds_retorno"], dados.mensagem.strip())
    except Exception as erro:
        logging.exception("Falha no chat do projeto %s", id_projeto)
        raise HTTPException(502, f"Não foi possível obter a resposta do assistente: {type(erro).__name__}") from erro
    return {"ds_mensagem": resposta, "html": em_html(resposta)}


@app.get("/")
def pagina_inicial():
    return FileResponse(PASTA_INTERFACE / "index.html")


app.mount("/interface", StaticFiles(directory=PASTA_INTERFACE), name="interface")
