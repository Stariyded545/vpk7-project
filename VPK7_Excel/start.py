"""Одна команда для старта. Все дочерние процессы останавливаются вместе."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def run():
    os.chdir(Path(__file__).resolve().parent)
    args = argparse.ArgumentParser()
    args.add_argument("--cloud", action="store_true", help="Только основной и расчётный API")
    args.add_argument("--offline", action="store_true", help="Имитировать недоступность источника курсов локально")
    options = args.parse_args()
    services = []

    def launch(*params):
        services.append(subprocess.Popen([sys.executable, "-m", *params]))

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        if not options.cloud:
            if options.offline:
                os.environ["CBR_OFFLINE"] = "1"
            launch("http.server", "5500", "--bind", "127.0.0.1", "--directory", "frontend")
            print("Интерфейс — http://127.0.0.1:5500", flush=True)
            print("Swagger — http://127.0.0.1:8000/docs", flush=True)

        launch("uvicorn", "decision_service:app", "--host", "127.0.0.1", "--port", "8001")
        host = "0.0.0.0" if options.cloud else "127.0.0.1"
        launch("uvicorn", "main:app", "--host", host, "--port", "8000")
        while all(p.poll() is None for p in services):
            time.sleep(0.5)
        sys.exit("Один из процессов остановлен. Проверьте сообщения выше и занятость портов.")
    except KeyboardInterrupt:
        pass
    finally:
        for p in services:
            if p.poll() is None:
                p.terminate()
        for p in services:
            try:
                p.wait(timeout=4)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


if __name__ == "__main__":
    run()
