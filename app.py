import os
import threading
import time
import subprocess
import webbrowser
from database import init_db
from server import run_server

PORT = int(os.environ.get("PORT", "5055"))
BIND_ADDRESS = os.environ.get("PROTUNE_BIND", "127.0.0.1")
APP_URL = f"http://127.0.0.1:{PORT}"

def launch_native_window():
    edge_paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    ]
    edge_exe = None
    for p in edge_paths:
        if os.path.exists(p):
            edge_exe = p
            break

    # Wait 0.5s for server to start
    time.sleep(0.6)

    if edge_exe:
        print(f"Abriendo ProTune Radio en modo aplicación de escritorio (Edge)...")
        # Launch borderless desktop app window
        subprocess.Popen([
            edge_exe,
            f"--app={APP_URL}",
            "--window-size=1240,820"
        ])
    else:
        print(f"Abriendo en navegador predeterminado: {APP_URL}")
        webbrowser.open(APP_URL)

def main():
    print("=" * 60)
    print(" 📻 ProTune Radio HD Pro - Edición Mejorada con Caster.fm")
    print("=" * 60)
    
    # 1. Initialize DB
    print("[1/2] Inicializando base de datos local y emisoras...")
    init_db()

    # 2. Start Web Server
    print(f"[2/2] Iniciando servidor en {APP_URL}...")
    server = run_server(host=BIND_ADDRESS, port=PORT)

    if os.environ.get("PROTUNE_DESKTOP", "1") == "1":
        threading.Thread(target=launch_native_window, daemon=True).start()

    # 4. Serve requests
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido. ¡Hasta pronto!")
        server.server_close()

if __name__ == "__main__":
    main()
