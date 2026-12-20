"""luke_sign (pure-Python Ed25519 for release manifests): RFC 8032 test vectors, a cross-check against the
`cryptography` package when it is installed, and refusals of malformed input (2026-12-20). Offline."""
import os
import sys
from pathlib import Path

IFACE = next(p / "interface" for p in Path(__file__).resolve().parents if (p / "interface" / "luke_sign.py").is_file())
sys.path.insert(0, str(IFACE))
import luke_sign as S  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-300:]}]"), flush=True)


# RFC 8032 section 7.1, tests 1-3
VECTORS = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
     "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
]
for i, (seed, pub, msg, sig) in enumerate(VECTORS, 1):
    seed, pub, msg, sig = (bytes.fromhex(x) for x in (seed, pub, msg, sig))
    check(S.public_key(seed) == pub, f"RFC 8032 test {i}: public key")
    check(S.sign(seed, msg) == sig, f"RFC 8032 test {i}: signature")
    check(S.verify(pub, msg, sig), f"RFC 8032 test {i}: verifies")
    check(not S.verify(pub, msg + b"x", sig), f"RFC 8032 test {i}: another message does not verify")

seed, pub, msg, sig = (bytes.fromhex(x) for x in VECTORS[0])
flipped = bytearray(sig)
flipped[10] ^= 1
check(not S.verify(pub, msg, bytes(flipped)), "one flipped bit in R is refused")
flipped = bytearray(sig)
flipped[50] ^= 1
check(not S.verify(pub, msg, bytes(flipped)), "one flipped bit in S is refused")
big_s = sig[:32] + (int.from_bytes(sig[32:], "little") + S._L).to_bytes(32, "little")
check(not S.verify(pub, msg, big_s), "S + L (a malleated signature) is refused")
check(not S.verify(pub, msg, sig[:63]), "a short signature is refused")
check(not S.verify(pub[:31], msg, sig), "a short public key is refused")
check(not S.verify(b"\xff" * 32, msg, sig), "a public key that is not a point is refused")
check(not S.verify(None, msg, sig) and not S.verify(pub, msg, "text"), "wrong types give False, never an error")

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    from cryptography.hazmat.primitives import serialization as ser
except ImportError:
    print("skip cross-check: cryptography is not installed")
else:
    agree = True
    for n in range(12):
        seed = os.urandom(32)
        m = os.urandom(n * 37)
        k = Ed25519PrivateKey.from_private_bytes(seed)
        pub = k.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw)
        theirs = k.sign(m)
        mine = S.sign(seed, m)
        try:
            Ed25519PublicKey.from_public_bytes(pub).verify(mine, m)
            accepted = True
        except Exception:  # noqa: BLE001
            accepted = False
        agree &= S.public_key(seed) == pub and mine == theirs and S.verify(pub, m, theirs) and accepted
    check(agree, "12 random keys and messages: the same keys and signatures as `cryptography`, each accepts the other's")

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
