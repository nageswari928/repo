import threading
import time
import urllib.request
import uvicorn
import main

server = uvicorn.Server(uvicorn.Config(main.app, host='127.0.0.1', port=8000, log_level='warning'))
thread = threading.Thread(target=server.run, daemon=True)
thread.start()

for _ in range(20):
    try:
        with urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2) as response:
            print(response.status)
            print(response.read().decode())
            break
    except Exception:
        time.sleep(0.25)
else:
    raise SystemExit('server did not start')
