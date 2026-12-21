import re
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

SRC = Path("IP.txt")
if not SRC.exists():
    raise SystemExit("当前目录下没有找到 IP.txt")

print(f"读取文件: {SRC}")

lines = [l.strip() for l in SRC.read_text(encoding="utf-8-sig").splitlines() if l.strip()]

# 测速文件：Cloudflare 的 10MB 下载
TEST_BYTES = 10_000_000
TEST_HOST = "speed.cloudflare.com"
TEST_PATH = f"/__down?bytes={TEST_BYTES}"

def get_ms(line: str) -> int:
    m = re.search(r"-(\d+)ms", line)
    return int(m.group(1)) if m else 999999

def test_one(line: str):
    """返回 (原行, Mbps 或 None)"""
    m = re.match(r'^([\d.]+):(\d+)#(.+)$', line)
    if not m:
        return line, None

    ip, port, rest = m.groups()

    cmd = [
        "curl", "-k", "-s", "-o", "/dev/null",
        "-w", "%{speed_download}",
        "--max-time", "20",
        "--connect-timeout", "5",
        "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "--resolve", f"{TEST_HOST}:{port}:{ip}",
        f"https://{TEST_HOST}:{port}{TEST_PATH}",
    ]

    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        bps = float(r.stdout.strip()) if r.stdout.strip() else 0.0
        mbps = bps * 8 / 1_000_000  # bytes/s -> Mbps
        return line, mbps
    except Exception:
        return line, 0.0

results = []

with ThreadPoolExecutor(max_workers=10) as ex:
    fut_map = {ex.submit(test_one, l): l for l in lines}
    for f in as_completed(fut_map):
        line, mbps = f.result()
        if mbps is None:
            results.append(line)
        else:
            results.append(f"{line}--{mbps:.2f}Mbps")

# 按 ms 升序排序
results.sort(key=get_ms)

out = SRC.with_name("CF-Proxy-IP.txt")
out.write_text("\n".join(results) + "\n", encoding="utf-8")
print(f"已输出: {out}")
