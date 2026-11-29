"""Abre o Daedalus Lab numa janela própria: inicia a API (api.py) e mostra a tela.

Uso: python app_desktop.py  (ou o atalho DaedalusLab.bat). Sem o pywebview instalado, abre no navegador.
"""
import socket
import threading
import time
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORTA = 8000


def _porta_aberta() -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, PORTA)) == 0


def main():
    servidor = uvicorn.Server(uvicorn.Config("api:app", host=HOST, port=PORTA, log_level="info"))
    threading.Thread(target=servidor.run, daemon=True).start()
    for _ in range(300):
        if _porta_aberta():
            break
        time.sleep(0.2)
    url = f"http://{HOST}:{PORTA}/"
    try:
        import webview
    except ImportError:
        webbrowser.open(url)
        print(f"Daedalus Lab aberto em {url}. Feche esta janela para encerrar.")
        threading.Event().wait()
        return
    webview.create_window("Daedalus Lab", url, width=1280, height=860, min_size=(960, 640))
    webview.start()
    servidor.should_exit = True


if __name__ == "__main__":
    main()
