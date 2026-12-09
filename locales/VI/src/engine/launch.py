"""One click: serve offline dashboard with standard library and open browser."""
import os, sys, threading, webbrowser
from pathlib import Path

def main():
    os.chdir(Path(__file__).resolve().parent)
    from app import check_seal_light, create_server
    print('[1/2] Kiểm tra dữ liệu validation đã khóa...')
    try:
        check_seal_light()
    except Exception as e:
        print('DUNG: dữ liệu validation bị thay đổi hoặc thiếu:', e)
        return 1
    server = create_server(0)
    link = f'http://127.0.0.1:{server.server_port}/'
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print('[2/2] DEMO DANG CHAY:', link)
    print('Trình xem kết quả không cần cài thư viện ngoài. Để chạy mô phỏng mới cần NumPy.')
    print('Giữ cửa sổ này mở. Nhấn Ctrl+C hoặc đóng cửa sổ để tắt server.')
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
