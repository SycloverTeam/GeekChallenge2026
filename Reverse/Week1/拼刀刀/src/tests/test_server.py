import concurrent.futures
import json
from pathlib import Path
import socket
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from protocol import decode_invite, encode_invite, redeem
from server import Handler, Server, load_flag

FLAG = "flag{ju5t_0n3_m0r3_n3w_u53r_LOCAL_TEST_ONLY}"


class Rules(unittest.TestCase):
    def test_invites(self):
        self.assertEqual(encode_invite(6), "KD-1357246E")
        self.assertEqual(encode_invite(1000), "KD-13572780")
        for serial in (1, 6, 9, 10, 11, 1000, 2**31 - 1):
            code = encode_invite(serial)
            self.assertEqual(decode_invite(code), serial)
            self.assertEqual(decode_invite("KD-" + code[3:].lower()), serial)

    def test_invalid_codes(self):
        for code in (None, 123, "", "kd-1357246e", "KD-13572468", "KD-93572468", "KD-+357246E", "KD-1357246G", "KD-1357246E\n", "KD-5D9DE12D-8919F04B-0120691E-443B95D7"):
            with self.assertRaises(ValueError):
                decode_invite(code)
        for serial in (0, -1, 2**31, True):
            with self.assertRaises(ValueError):
                encode_invite(serial)

    def test_two_independent_conditions(self):
        for first in range(1, 11):
            for second in (6, 9, 999, 1000, 1001):
                result = redeem({"op": "redeem", "lucky_code": encode_invite(first), "special_code": encode_invite(second)}, FLAG)
                self.assertEqual(result["ok"], first == 6 and second == 1000)
        for request in (None, [], {}, {"op": "redeem", "lucky_code": 123, "special_code": None}):
            self.assertFalse(redeem(request, FLAG)["ok"])


class FlagLoading(unittest.TestCase):
    def test_complete_flag_override(self):
        self.assertEqual(load_flag({"FLAG": FLAG, "SYC_FLAG": "ignored"}), FLAG)

    def test_platform_token_is_wrapped_once(self):
        self.assertEqual(load_flag({"SYC_FLAG": "instance-token"}), "SYC{instance-token}")
        self.assertEqual(load_flag({"SYC_FLAG": "SYC{instance-token}"}), "SYC{instance-token}")

    def test_custom_platform_variable(self):
        env = {"FLAG_ENV_NAME": "INSTANCE_TOKEN", "FLAG_WRAP": "flag", "INSTANCE_TOKEN": "abc"}
        self.assertEqual(load_flag(env), "flag{abc}")

    def test_missing_or_invalid_flag_fails_closed(self):
        for env in ({}, {"SYC_FLAG": "bad\nvalue"}):
            with self.assertRaises(SystemExit):
                load_flag(env)

    def test_platform_answer_is_preserved_exactly(self):
        for body in ("00000000-0000-4000-8000-000000000001", "ju5t_0n3_m0r3_n3w_u53r_a1b2c3d4"):
            env = {"SYC_FLAG": body}
            self.assertEqual(load_flag(env), "SYC{" + body + "}")
            self.assertEqual(env, {"SYC_FLAG": body})
        with self.assertRaises(SystemExit):
            load_flag({"SYC_FLAG": "x" * 513})


class TCP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(("127.0.0.1", 0), Handler)
        cls.server.flag = FLAG
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def exchange(self, data, fragmented=False):
        with socket.create_connection(("127.0.0.1", self.port), timeout=3) as connection:
            if fragmented:
                for i in range(0, len(data), 3):
                    connection.sendall(data[i:i + 3])
            else:
                connection.sendall(data)
            connection.shutdown(socket.SHUT_WR)
            with connection.makefile("rb") as stream:
                return json.loads(stream.readline(4097))

    def request(self):
        return json.dumps({"op": "redeem", "lucky_code": encode_invite(6), "special_code": encode_invite(1000)}).encode() + b"\n"

    def test_fragmented_replay(self):
        expected = {"ok": True, "flag": FLAG}
        self.assertEqual(self.exchange(self.request(), True), expected)
        self.assertEqual(self.exchange(self.request()), expected)

    def test_ping_has_no_flag(self):
        self.assertEqual(self.exchange(b'{"op":"ping"}\n', True), {"ok": True})
        request = {"op": "redeem", "lucky_code": encode_invite(9), "special_code": encode_invite(1000)}
        self.assertEqual(self.exchange(json.dumps(request).encode() + b"\n"),
                         {"ok": False, "error": "NOT_ELIGIBLE"})

    def test_bad_frames(self):
        for payload in (b"{}", b"[]\n", b"\xff\n", b'{"op":NaN}\n', b"{" * 5000 + b"\n", b"[" * 2000 + b"\n"):
            self.assertFalse(self.exchange(payload)["ok"])

    def test_parallel_requests(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda _: self.exchange(self.request()), range(24)))
        self.assertTrue(all(r == {"ok": True, "flag": FLAG} for r in results))


if __name__ == "__main__":
    unittest.main()
