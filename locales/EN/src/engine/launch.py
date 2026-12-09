"""One click: serve offline dashboard with standard library and open browser."""
import os, sys, threading, webbrowser
from pathlib import Path

def main():
    os.chdir(Path(__file__).resolve().parent)
    from app import check_seal_light, create_server
    print('[1/2] Checking locked validation data...')
    try:
        check_seal_light()
    except Exception as e:
        print('STOP: locked validation data changed or missing:', e)
        return 1
    server = create_server(0)
    link = f'http://127.0.0.1:{server.server_port}/'
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print('[2/2] DEMO RUNNING:', link)
    print('Dashboard needs no external libraries. New synthetic simulations require NumPy.')
    print('Keep this window open. Press Ctrl+C or close it to stop the server.')
    try:
        webbrowser.open(link)
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0
if __name__ == '__main__':
    sys.exit(main())
