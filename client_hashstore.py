#!/usr/bin/env python3

from pathlib import Path
import socket
import sys

HOST = "127.0.0.1"
PORT = 9000
SCRIPT_DIR = Path(__file__).resolve().parent


def recv_line(sock):
    data = bytearray()
    while True:
        chunk = sock.recv(1)
        if not chunk:
            raise ConnectionError("Spojenie bolo zatvorene pri citani riadku")
        data += chunk
        if chunk == b"\n":
            break
    return data.decode("utf-8", errors="replace").rstrip("\n")


def recv_exact(sock, length):
    data = bytearray()
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise ConnectionError("Spojenie bolo zatvorene pri citani dat")
        data += chunk
    return bytes(data)


def parse_status(line):
    parts = line.split(maxsplit=2)
    if len(parts) < 2:
        raise ValueError(f"Neplatna odpoved servera: {line}")
    return parts


def cmd_list():
    with socket.create_connection((HOST, PORT)) as sock:
        sock.sendall(b"LIST\n")
        header = recv_line(sock)
        print(header)

        status = parse_status(header)
        if status[0] != "200":
            return

        header_parts = header.split(maxsplit=2)
        if len(header_parts) < 3:
            raise ValueError("LIST: chyba pocet poloziek v hlavicke")

        count = int(header_parts[2])
        for _ in range(count):
            print(recv_line(sock))


def cmd_upload_bytes(data, description):
    with socket.create_connection((HOST, PORT)) as sock:
        command = f"UPLOAD {len(data)} {description}\n".encode("utf-8")
        sock.sendall(command)
        sock.sendall(data)
        print(recv_line(sock))


def cmd_upload_file(file_path, description):
    src = Path(file_path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"Subor neexistuje: {src}")
    cmd_upload_bytes(src.read_bytes(), description)


def sanitize_filename(name):
    safe = []
    for ch in name:
        if ch.isalnum() or ch in ("-", "_", "."):
            safe.append(ch)
        else:
            safe.append("_")
    result = "".join(safe).strip("._")
    return result if result else "download"


def cmd_get(file_hash):
    with socket.create_connection((HOST, PORT)) as sock:
        sock.sendall(f"GET {file_hash}\n".encode("utf-8"))
        header = recv_line(sock)
        print(header)

        status = parse_status(header)
        if status[0] != "200":
            return

        parts = header.split(maxsplit=3)
        if len(parts) < 4:
            raise ValueError("GET: neplatna hlavicka")

        length = int(parts[2])
        description = parts[3]
        data = recv_exact(sock, length)

        out_name = f"down_{sanitize_filename(description)}"
        out_path = SCRIPT_DIR / out_name
        out_path.write_bytes(data)
        print(f"Subor bol ulozeny do: {out_path.name}")


def cmd_delete(file_hash):
    with socket.create_connection((HOST, PORT)) as sock:
        sock.sendall(f"DELETE {file_hash}\n".encode("utf-8"))
        print(recv_line(sock))


def print_help():
    print("Pouzitie:")
    print("  python client_hashstore.py list")
    print("  python client_hashstore.py get <hash>")
    print("  python client_hashstore.py upload <subor> <popis>")
    print("  python client_hashstore.py upload-demo")
    print("  python client_hashstore.py upload-stdin <popis>")
    print("  python client_hashstore.py delete <hash>")


def main():
    if len(sys.argv) < 2:
        print_help()
        return 1

    command = sys.argv[1].lower()

    try:
        if command == "list":
            cmd_list()
        elif command == "get":
            if len(sys.argv) < 3:
                raise ValueError("Chyba: get vyzaduje argument <hash>")
            cmd_get(sys.argv[2])
        elif command == "upload":
            if len(sys.argv) < 4:
                raise ValueError("Chyba: upload vyzaduje <subor> <popis>")
            cmd_upload_file(sys.argv[2], sys.argv[3])
        elif command == "upload-demo":
            demo_data = b"Toto su hardcoded data pre upload z klienta.\n"
            cmd_upload_bytes(demo_data, "demo_hardcoded")
        elif command == "upload-stdin":
            if len(sys.argv) < 3:
                raise ValueError("Chyba: upload-stdin vyzaduje <popis>")
            payload = sys.stdin.buffer.read()
            cmd_upload_bytes(payload, sys.argv[2])
        elif command == "delete":
            if len(sys.argv) < 3:
                raise ValueError("Chyba: delete vyzaduje argument <hash>")
            cmd_delete(sys.argv[2])
        else:
            raise ValueError(f"Neznamy prikaz: {command}")
        return 0
    except Exception as exc:
        print(f"Chyba: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
