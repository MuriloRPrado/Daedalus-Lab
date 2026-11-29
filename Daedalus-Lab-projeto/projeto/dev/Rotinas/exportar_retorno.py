######################### BIBLIOTECAS ###################################
from database import engine, RetornoCientista
from Rotinas.configuracao import PASTA_RETORNOS
from sqlalchemy import select
from sqlalchemy.orm import Session
#########################################################################

# Caminho da pasta onde o arquivo será armazenado
pasta = PASTA_RETORNOS

def nome_arquivo_retorno(id_projeto: int) -> str:
    """Nome do arquivo do relatório final da Calíope: pesquisaComposicaoMateriais_IDProjeto<id>.md"""
    return f"pesquisaComposicaoMateriais_IDProjeto{id_projeto}.md"


'''Função para consultar se há retorno dentro da tabela de retornos dos cientistas'''
def gerar_arquivo_retorno_cientistas(id_pesquisa: int, id_projeto: int, nm_agente: str):
    with Session(engine) as session:
        retorno = select(
            RetornoCientista.id_ret_cientistas,
            RetornoCientista.id_projeto,
            RetornoCientista.nm_agente,
            RetornoCientista.ds_retorno,
            RetornoCientista.dt_criacao
        ).where(RetornoCientista.id_ret_cientistas == id_pesquisa, RetornoCientista.id_projeto == id_projeto, RetornoCientista.nm_agente == nm_agente)     # Consulta se existe registro com ID projeto e nome de agente pesquisado
        resultado = session.execute(retorno).one_or_none()                                              # Retorna a consulta

    if resultado is not None:
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / nome_arquivo_retorno(resultado.id_projeto)                                    # Cria o arquivo com o seguinte formato: pesquisaComposicaoMateriais_IDProjetoNr.md

        with arquivo.open("w", encoding="utf-8") as f:
            f.write(resultado.ds_retorno)                                                               # Após criar o arquivo, armazena o retorno da consulta dentro dele

        return arquivo                                                                                  # Retorna o arquivo
    else:
        return "Não existe retorno registrado"                                                          # Caso não tenha registro, retorno essa mensagem

