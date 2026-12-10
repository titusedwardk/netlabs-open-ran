import asyncio
import os
import socket
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tcp_tunnel as T  # noqa: E402
import udp_over_tcp as U  # noqa: E402


def free_port(kind=socket.SOCK_STREAM):
    try:
        s = socket.socket(socket.AF_INET, kind)
    except PermissionError:
        raise unittest.SkipTest("sandbox denies sockets; run relay integration on an authorized host")
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Framing(unittest.TestCase):
    def test_split_and_joined_frames(self):
        datagrams = [b"", b"x", os.urandom(1500), os.urandom(65535)]
        stream = b"".join(U.frame(d) for d in datagrams)
        d = U.Deframer()
        out = []
        for i in range(0, len(stream), 7):          # arbitrary TCP segmentation
            out += d.feed(stream[i:i + 7])
        self.assertEqual(out, datagrams)
        self.assertEqual(d.feed(stream), datagrams)  # all at once


class RelayEndToEnd(unittest.TestCase):
    """site 'WireGuard' -> client relay -> TCP -> hub relay -> hub 'WireGuard' (an echo that answers to its sender)."""

    def test_datagrams_both_ways_and_pause(self):
        async def scenario():
            loop = asyncio.get_running_loop()
            hub_wg_port, relay_tcp_port, client_udp_port = free_port(socket.SOCK_DGRAM), free_port(), free_port(socket.SOCK_DGRAM)

            class Echo(asyncio.DatagramProtocol):
                def connection_made(self, t): self.t = t
                def datagram_received(self, data, src): self.t.sendto(b"hub:" + data, src)
            echo, _ = await loop.create_datagram_endpoint(Echo, local_addr=("127.0.0.1", hub_wg_port))
            server = await asyncio.start_server(
                lambda r, w: U.hub_connection(r, w, ("127.0.0.1", hub_wg_port)), "127.0.0.1", relay_tcp_port)
            client = U.Client(("127.0.0.1", client_udp_port), ("127.0.0.1", relay_tcp_port))
            await client.start()
            task = asyncio.create_task(client.run())
            await asyncio.wait_for(client.connected.wait(), 5)

            got = asyncio.Queue()

            class SiteWg(asyncio.DatagramProtocol):
                def datagram_received(self, data, src): got.put_nowait(data)
            site, _ = await loop.create_datagram_endpoint(SiteWg, remote_addr=("127.0.0.1", client_udp_port))
            big = os.urandom(1420)
            for payload in (b"handshake", big):
                site.sendto(payload)
                self.assertEqual(await asyncio.wait_for(got.get(), 5), b"hub:" + payload)

            client.paused = True                     # nothing crosses while UDP is being tested
            site.sendto(b"during-probe")
            with self.assertRaises(asyncio.TimeoutError):
                await asyncio.wait_for(got.get(), 0.5)
            client.paused = False
            site.sendto(b"after")
            self.assertEqual(await asyncio.wait_for(got.get(), 5), b"hub:after")

            task.cancel()
            site.close(); echo.close(); server.close()
        asyncio.run(scenario())


class FakeWg:
    def __init__(self, endpoint="203.0.113.11:51820", age=10):
        self.ep, self.age, self.sets = endpoint, age, []

    def endpoint(self): return self.ep
    def handshake_age(self): return self.age

    def set_endpoint(self, ep):
        self.ep = ep
        self.sets.append(ep)


class FakeRelay:
    def __init__(self):
        self.paused = False
        self.paused_seen = []
        self.connected = asyncio.Event()


class FakeFw:
    def __init__(self): self.blocked, self.log = False, []
    def block(self): self.blocked = True; self.log.append("block")
    def unblock(self): self.blocked = False; self.log.append("unblock")


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


CFG = {"local_udp": 51821, "udp_endpoint": "203.0.113.11:51820", "hub_ip": "10.200.0.1", "mode": "auto"}
TCP = "127.0.0.1:51821"


def controller(wg, hub_answers, udp_open, relay=None, cfg=CFG, fw=None):
    clock = Clock()
    relay = relay or FakeRelay()
    calls = {"ping": 0, "probe": 0}

    def ping_hub(count=3, wait=2):
        calls["ping"] += 1
        relay.paused_seen.append(relay.paused)
        return hub_answers(wg.ep)

    def probe():
        calls["probe"] += 1
        return udp_open()
    return T.Controller(dict(cfg), wg, relay, ping_hub, probe, clock, fw=fw), clock, calls, relay


class Control(unittest.TestCase):
    def test_healthy_udp_is_left_alone(self):
        wg = FakeWg(age=40)
        ctl, clock, calls, _ = controller(wg, lambda ep: True, lambda: True)
        for _ in range(100):
            clock.t += 5; ctl.tick()
        self.assertEqual(wg.sets, [])
        self.assertEqual(calls["ping"], 0)

    def test_blocked_udp_falls_back_to_tcp(self):
        wg = FakeWg(age=200)
        ctl, clock, _, _ = controller(wg, lambda ep: ep == TCP, lambda: False)
        clock.t += 5; ctl.tick()
        self.assertEqual(wg.ep, TCP)
        self.assertIn("200 s old", ctl.reason)

    def test_stale_handshake_but_hub_answers_stays_on_udp(self):
        wg = FakeWg(age=200)
        ctl, clock, _, _ = controller(wg, lambda ep: True, lambda: False)
        clock.t += 5; ctl.tick()
        self.assertEqual(wg.sets, [])

    def test_no_handshake_after_start_grace(self):
        wg = FakeWg(age=None)
        ctl, clock, _, _ = controller(wg, lambda ep: ep == TCP, lambda: False)
        clock.t += 10; ctl.tick()
        self.assertEqual(wg.sets, [])               # still inside the start grace
        clock.t += T.START_GRACE_S; ctl.tick()
        self.assertEqual(wg.ep, TCP)

    def test_direct_tries_back_off_while_everything_udp_is_blocked(self):
        wg = FakeWg(endpoint=TCP, age=30)
        ctl, clock, calls, _ = controller(wg, lambda ep: ep == TCP, lambda: False)
        tries = []
        for _ in range(int(24 * 3600 / 5)):         # a whole day blocked
            clock.t += 5
            before = len(wg.sets); ctl.tick()
            if len(wg.sets) > before:
                tries.append(clock.t)
        self.assertEqual(wg.ep, TCP)
        self.assertLessEqual(len(tries), 14)        # one tick per try, each a <=10 s gap: under 2.5 min of gaps a day
        gaps = [b - a for a, b in zip(tries, tries[1:])]
        self.assertLessEqual(gaps[0], 11 * 60)
        self.assertLessEqual(max(gaps), T.MAX_BACKOFF_S + T.PROBE_S + 10)

    def test_hub_udp_open_but_public_dns_blocked_returns_to_udp(self):
        # 15 Oct 15:48: WireGuard to the hub worked again while DNS/NTP to the internet stayed blocked
        wg = FakeWg(endpoint=TCP, age=30)
        ctl, clock, _, _ = controller(wg, lambda ep: True, lambda: False)
        for _ in range(int(11 * 60 / 5)):
            clock.t += 5; ctl.tick()
        self.assertEqual(wg.ep, "203.0.113.11:51820")

    def test_udp_returns(self):
        wg = FakeWg(endpoint=TCP, age=30)
        ctl, clock, calls, relay = controller(wg, lambda ep: True, lambda: True)
        clock.t += T.PROBE_S + 1; ctl.tick()
        self.assertEqual(wg.ep, "203.0.113.11:51820")
        self.assertEqual(relay.paused_seen, [True])   # the test ping ran with the relay paused
        self.assertFalse(relay.paused)
        self.assertEqual(ctl.reason, "UDP works again")

    def test_failed_udp_try_backs_off(self):
        wg = FakeWg(endpoint=TCP, age=30)
        ctl, clock, _, _ = controller(wg, lambda ep: ep == TCP, lambda: True)   # public UDP open, 51820 still blocked
        tries = []
        for _ in range(int(4 * 3600 / 5)):
            clock.t += 5
            before = len(wg.sets); ctl.tick()
            if len(wg.sets) > before:
                tries.append(clock.t)
        gaps = [b - a for a, b in zip(tries[::2], tries[2::2])]
        self.assertTrue(all(g2 >= g1 for g1, g2 in zip(gaps, gaps[1:])), gaps)
        self.assertEqual(wg.ep, TCP)
        self.assertLessEqual(len(tries) // 2, 7)

    def test_mode_tcp_pins_tcp(self):
        wg = FakeWg(age=10)
        ctl, clock, _, _ = controller(wg, lambda ep: True, lambda: True, cfg=dict(CFG, mode="tcp"))
        clock.t += 5; ctl.tick()
        self.assertEqual(wg.ep, TCP)
        clock.t += 24 * 3600; ctl.tick()
        self.assertEqual(wg.ep, TCP)


class RoamingBack(unittest.TestCase):
    """15 Oct, laptop: inbound UDP from the hub still arrived while outbound UDP was blocked, so every hub handshake
    retry made WireGuard roam back to UDP and the tunnel never came up over TCP."""

    def test_roam_back_is_undone_and_hub_udp_blocked(self):
        wg, fw = FakeWg(age=200), FakeFw()
        ctl, clock, _, _ = controller(wg, lambda ep: ep == TCP, lambda: False, fw=fw)
        clock.t += 5; ctl.tick()
        self.assertEqual(wg.ep, TCP)
        self.assertTrue(fw.blocked)
        for _ in range(10):
            wg.ep = "203.0.113.11:51820"          # WireGuard roamed on a hub packet
            clock.t += 5; ctl.tick()
            self.assertEqual(wg.ep, TCP)
        self.assertEqual(ctl.roamed_back, 10)
        self.assertEqual(ctl.switches, 1)        # one real switch, the rest are repairs

    def test_restart_while_on_tcp_keeps_tcp_and_blocks(self):
        fw = FakeFw()
        ctl, _, _, _ = controller(FakeWg(endpoint=TCP, age=30), lambda ep: True, lambda: False, fw=fw)
        self.assertEqual(ctl.want, "tcp")
        self.assertTrue(fw.blocked)

    def test_udp_try_unblocks_first_and_reblocks_on_failure(self):
        wg, fw = FakeWg(endpoint=TCP, age=30), FakeFw()
        seen = []
        ctl, clock, _, _ = controller(wg, lambda ep: seen.append(fw.blocked) or False, lambda: True, fw=fw)
        clock.t += T.PROBE_S + 1; ctl.tick()
        self.assertEqual(seen, [False])          # the UDP test ran with hub UDP allowed in
        self.assertTrue(fw.blocked)
        self.assertEqual(wg.ep, TCP)

    def test_udp_returns_unblocks(self):
        wg, fw = FakeWg(endpoint=TCP, age=30), FakeFw()
        ctl, clock, _, _ = controller(wg, lambda ep: True, lambda: True, fw=fw)
        clock.t += T.PROBE_S + 1; ctl.tick()
        self.assertFalse(fw.blocked)
        self.assertEqual(ctl.want, "udp")
        wg.ep = "203.0.113.11:51820"
        clock.t += 5; ctl.tick()
        self.assertEqual(wg.ep, "203.0.113.11:51820")   # no repair once UDP is the intended transport


class FirewallRule(unittest.TestCase):
    def test_rule_matches_only_the_hub_udp_source(self):
        rule = T.Firewall("203.0.113.11:51820").rule
        self.assertEqual(rule[:6], ["INPUT", "-p", "udp", "-s", "203.0.113.11", "--sport"])
        self.assertIn("51820", rule)
        self.assertEqual(rule[-2:], ["-j", "DROP"])


class SshCommand(unittest.TestCase):
    def test_forward_only_and_pinned_host_key(self):
        cfg = {"forward_port": 51822, "hub_relay": "127.0.0.1:51822",
               "ssh": {"host": "203.0.113.11", "port": 22, "user": "user", "key": "/etc/netlabs5g/tcp-tunnel.key",
                       "known_hosts": "/etc/netlabs5g/tcp-tunnel.known_hosts"}}
        cmd = T.Ssh(cfg).command()
        self.assertIn("-N", cmd)
        self.assertIn("StrictHostKeyChecking=yes", cmd)
        self.assertIn("127.0.0.1:51822:127.0.0.1:51822", cmd)
        self.assertEqual(cmd[-1], "user@203.0.113.11")


if __name__ == "__main__":
    unittest.main()
