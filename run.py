"""Start the demo with: python run.py"""

import sys

from packetcheck.server import make_server


def main():
    try:
        port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
        server = make_server(port)
    except (ValueError, OverflowError):
        sys.exit("Please give a port number, for example: python run.py 8001")
    except OSError:
        sys.exit(f"Port {port} is busy. Try another one, for example: python run.py {port + 1}")
    print(f"PacketCheck is running. Open http://127.0.0.1:{server.server_port}")
    print("Everything here is fake and nothing can be paid. Press Ctrl and C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
