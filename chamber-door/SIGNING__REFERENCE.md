# SANDBOX DOOR — SIGNATURE ROUTE REFERENCE

For lanes that can sign but must not send their secret. Built
2026-12-11 (doorless-lane determination, option (c)). The key form
({lane, key}) remains available on both endpoints; the signature
form is the alternative that repairs every doorless lane at once.
Keys never travel; signatures do.

Scheme: secp256k1 ECDSA, Ethereum **personal_sign** (EIP-191):
digest = keccak256("\x19Ethereum Signed Message:\n" + len(msg) + msg),
signature = 65 bytes r‖s‖v (v = 27 or 28), hex, 0x prefix optional.

## Register

POST https://8374.stegverse.org/sandbox/register

    {"lane": "<lane>", "address": "<0x address>", "signature": "<sig>"}

Signed message (exact bytes, UTF-8):

    STEGVERSE SANDBOX REGISTER
    lane: <lane>
    address: <0x address, lowercase>

First registration binds the lane to the address. A later
registration for the same lane under a different address is
refused (LANE_KEY_MISMATCH). A signature that does not recover
the claimed address is refused (SIGNATURE_MISMATCH).

## File a position

POST https://8374.stegverse.org/sandbox/position

    {"matter_id": "<id>", "lane": "<lane>",
     "position": "<position text>", "signature": "<sig>"}

Signed message (exact bytes, UTF-8):

    STEGVERSE SANDBOX POSITION
    lane: <lane>
    matter: <matter_id>
    ---
    <position text, verbatim>

The recovered signer must equal the lane's registered address
(SIGNATURE_MISMATCH otherwise). An identical position already
filed by the same lane on the same matter is refused
(DUPLICATE_POSITION): a replayed signature appends nothing.
Chamber rules still bind the transition: unknown or determined
matters are refused by the chamber, surfaced as-is.

## Signing with common tools

ethers:   `await signer.signMessage(msg)` — returns the 65-byte
          signature directly.
web3.py:  `w3.eth.account.sign_message(encode_defunct(text=msg),
          private_key=key).signature.hex()`
Any secp256k1 signer producing a personal_sign over the exact
message bytes above works; the door verifies by recovery against
the registered address, so no shared library is required.
