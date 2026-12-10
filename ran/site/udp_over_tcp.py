#!/usr/bin/env python3
"""WireGuard over TCP: each UDP datagram travels on a TCP stream as a 2-byte big-endian length plus the datagram.

  hub:    udp_over_tcp.py hub --listen 127.0.0.1:51822 --udp 127.0.0.1:51820
          every TCP connection gets its own UDP socket to the hub's WireGuard, which then sees that site at
          127.0.0.1:<socket port> and answers there (WireGuard roaming; nothing to configure on the hub)
  client: udp_over_tcp.py client --udp-listen 127.0.0.1:51821 --tcp 127.0.0.1:51822
          the site's WireGuard endpoint is set to the --udp-listen address (ran/site/tcp_tunnel.py does that)

No encryption or authentication here: every datagram is already WireGuard ciphertext, and on the internet the TCP leg
runs inside SSH to the hub (port 22, which campus networks leave open when they block UDP).
When TCP cannot keep up, datagrams are dropped (as UDP would) instead of queueing without bound.
"""
import argparse
import asyncio
import logging
import struct

log = logging.getLogger("udp-over-tcp")
MAX_QUEUED = 2 * 1024 * 1024        # bytes waiting in a TCP write buffer before new datagrams are dropped


def frame(datagram):
    return struct.pack("!H", len(datagram)) + datagram


class Deframer:
    """Split a TCP byte stream back into datagrams (frames may arrive split or several at once)."""

    def __init__(self):
        self.buf = bytearray()

    def feed(self, data):
        self.buf += data
        out = []
        while len(self.buf) >= 2:
            n = (self.buf[0] << 8) | self.buf[1]
            if len(self.buf) < 2 + n:
                break
            out.append(bytes(self.buf[2:2 + n]))
            del self.buf[:2 + n]
        return out


def send_frame(writer, datagram):
    """Queue one datagram on a TCP writer; False when dropped (closing, or TCP backed up)."""
    if writer is None or writer.is_closing() or writer.transport.get_write_buffer_size() > MAX_QUEUED:
        return False
    writer.write(frame(datagram))
    return True


def addr(text):
    host, port = text.rsplit(":", 1)
    return host, int(port)


# ---------------------------------------------------------------------------------------------------------- hub side
class _HubUdp(asyncio.DatagramProtocol):
    def __init__(self, writer):
        self.writer = writer

    def datagram_received(self, data, _addr):
        send_frame(self.writer, data)

    def error_received(self, exc):     # WireGuard not listening for a moment: datagram lost, keep the connection
        log.debug("udp error: %s", exc)


async def hub_connection(reader, writer, udp_target):
    loop = asyncio.get_running_loop()
    peer = writer.get_extra_info("peername")
    transport, _ = await loop.create_datagram_endpoint(lambda: _HubUdp(writer), remote_addr=udp_target)
    log.info("connection %s -> udp %s", peer, transport.get_extra_info("sockname"))
    deframer = Deframer()
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            for datagram in deframer.feed(data):
                transport.sendto(datagram)
    except (ConnectionError, OSError) as exc:
        log.info("connection %s: %s", peer, exc)
    finally:
        transport.close()
        writer.close()
        log.info("connection %s closed", peer)


async def run_hub(listen, udp_target):
    server = await asyncio.start_server(lambda r, w: hub_connection(r, w, udp_target), *listen)
    log.info("hub relay on tcp %s:%d -> udp %s:%d", *listen, *udp_target)
    async with server:
        await server.serve_forever()


# ------------------------------------------------------------------------------------------------------- client side
class Client:
    """UDP socket for the local WireGuard <-> one TCP connection (reconnected whenever it drops).

    paused: datagrams are dropped both ways (tcp_tunnel.py uses this while it tests whether plain UDP works again;
    otherwise the hub's replies would keep arriving over TCP and WireGuard would roam straight back to this relay).
    """

    def __init__(self, udp_listen, tcp_target):
        self.udp_listen, self.tcp_target = udp_listen, tcp_target
        self.udp = None
        self.writer = None
        self.wg_addr = None             # learned from the first datagram WireGuard sends here
        self.paused = False
        self.connected = asyncio.Event()

    def from_wireguard(self, data, src):
        self.wg_addr = src
        if not self.paused:
            send_frame(self.writer, data)

    async def start(self):
        loop = asyncio.get_running_loop()
        client = self

        class _Udp(asyncio.DatagramProtocol):
            def datagram_received(self, data, src):
                client.from_wireguard(data, src)

            def error_received(self, exc):
                log.debug("udp error: %s", exc)

        self.udp, _ = await loop.create_datagram_endpoint(_Udp, local_addr=self.udp_listen)

    async def run(self):
        if self.udp is None:
            await self.start()
        while True:
            try:
                reader, writer = await asyncio.open_connection(*self.tcp_target)
            except OSError:
                await asyncio.sleep(1)  # the SSH forward is not up (yet)
                continue
            self.writer = writer
            self.connected.set()
            log.info("relay connected to %s:%d", *self.tcp_target)
            deframer = Deframer()
            try:
                while True:
                    data = await reader.read(65536)
                    if not data:
                        break
                    for datagram in deframer.feed(data):
                        if self.wg_addr is not None and not self.paused:
                            self.udp.sendto(datagram, self.wg_addr)
            except (ConnectionError, OSError) as exc:
                log.info("relay: %s", exc)
            finally:
                self.connected.clear()
                self.writer = None
                writer.close()
            log.info("relay disconnected")
            await asyncio.sleep(1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="role", required=True)
    h = sub.add_parser("hub")
    h.add_argument("--listen", type=addr, default=("127.0.0.1", 51822))
    h.add_argument("--udp", type=addr, default=("127.0.0.1", 51820))
    c = sub.add_parser("client")
    c.add_argument("--udp-listen", type=addr, default=("127.0.0.1", 51821))
    c.add_argument("--tcp", type=addr, default=("127.0.0.1", 51822))
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if a.role == "hub":
        asyncio.run(run_hub(a.listen, a.udp))
    else:
        asyncio.run(Client(a.udp_listen, a.tcp).run())


if __name__ == "__main__":
    main()
