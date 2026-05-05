#!/usr/bin/env python3
"""End-to-end driver: polynomial -> KZG commit (Rust) -> Noir MSE circuit -> prove -> verify."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT        = Path(__file__).resolve().parent
NOIR_DIR    = ROOT / "mse_circuit"
PROVER_TOML = NOIR_DIR / "Prover.toml"
POLY_JSON   = ROOT / "poly_input.json"

SCALE_BITS = 16
SCALE      = 1 << SCALE_BITS
P_FIELD    = 21888242871839275222246405745257275088548364400416034343698204186575808495617
N          = 100
X_STEP     = 0.1


def encode_signed(x_float: float) -> str:
    v = round(x_float * SCALE)
    return str(P_FIELD + v if v < 0 else v)


def encode_eps(eps: float) -> str:
    return str(round(eps * SCALE * SCALE))


def horner(coeffs, x: float) -> float:
    r = 0.0
    for c in reversed(coeffs):
        r = r * x + c
    return r


def fmt_poly(coeffs) -> str:
    parts = []
    for i, c in enumerate(coeffs):
        if c == 0:
            continue
        if i == 0:
            parts.append(f"{c}")
        elif i == 1:
            parts.append(f"{c}*x")
        else:
            parts.append(f"{c}*x^{i}")
    return " + ".join(parts) if parts else "0"


def write_prover_toml(y_enc, v_enc, eps_enc, n_str):
    body = []
    body.append("y_tilde = [" + ", ".join(f'"{e}"' for e in y_enc) + "]")
    body.append("v = ["       + ", ".join(f'"{e}"' for e in v_enc) + "]")
    body.append(f'epsilon_tilde = "{eps_enc}"')
    body.append(f'n = "{n_str}"')
    PROVER_TOML.write_text("\n".join(body) + "\n")


def run(cmd, cwd=None):
    print(f"\n$ {' '.join(cmd)}")
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout, end="")
    if r.stderr:
        print(r.stderr, end="", file=sys.stderr)
    return r.returncode == 0


def prompt_inputs():
    print("=== Polynomial ZK pipeline ===")
    raw = input("Coefficients low->high (e.g. '1,2,3' or '1 2 3' = 1 + 2x + 3x^2): ").strip()
    tokens = raw.replace(",", " ").split()
    coeffs = [float(c) for c in tokens]
    if not coeffs:
        print("No coefficients given.")
        sys.exit(1)

    mode = ""
    while mode not in ("example", "counter"):
        mode = input("Mode [example / counter]: ").strip().lower()

    eps_in = input("Epsilon (blank -> 0.001): ").strip()
    epsilon = float(eps_in) if eps_in else 0.001

    return coeffs, mode, epsilon


def build_data(coeffs, mode, epsilon):
    noise_mag = 0.005 if mode == "example" else 0.5
    y_enc, v_enc = [], []
    sse = 0.0
    for i in range(N):
        x_i = i * X_STEP
        v_i = horner(coeffs, x_i)
        n_i = noise_mag if i % 2 == 0 else -noise_mag
        y_i = v_i + n_i
        sse += (v_i - y_i) ** 2
        v_enc.append(encode_signed(v_i))
        y_enc.append(encode_signed(y_i))
    mse = sse / N
    return y_enc, v_enc, mse, noise_mag


def kzg_step(coeffs):
    POLY_JSON.write_text(json.dumps({
        "coeffs": coeffs,
        "eval_point": 5.0,
        "extra_points": [2.0, 5.0, 7.0],
    }, indent=2))
    print(f"Wrote {POLY_JSON}")
    print("\n--- Phase 1-4 KZG: commit / evaluate / batch verify ---")
    return run(["cargo", "run", "--quiet"], cwd=ROOT)


def noir_pipeline(mode):
    target = NOIR_DIR / "target"
    if target.exists():
        shutil.rmtree(target)

    print("\n--- nargo compile ---")
    if not run(["nargo", "compile"], cwd=NOIR_DIR):
        print("Compile failed.")
        return False, "compile_fail"

    print("\n--- nargo execute (witness) ---")
    if not run(["nargo", "execute"], cwd=NOIR_DIR):
        return False, "execute_fail"

    print("\n--- bb write_vk ---")
    if not run(["bb", "write_vk",
                "-b", "target/mse_circuit.json",
                "-o", "target/vk"], cwd=NOIR_DIR):
        return False, "vk_fail"

    print("\n--- bb prove ---")
    if not run(["bb", "prove",
                "-b", "target/mse_circuit.json",
                "-w", "target/mse_circuit.gz",
                "-o", "target/proof"], cwd=NOIR_DIR):
        return False, "prove_fail"

    print("\n--- bb verify ---")
    if not run(["bb", "verify",
                "-k", "target/vk/vk",
                "-p", "target/proof/proof",
                "-i", "target/proof/public_inputs"], cwd=NOIR_DIR):
        return False, "verify_fail"

    return True, "verified"


def main():
    coeffs, mode, epsilon = prompt_inputs()

    print(f"\nP(x) = {fmt_poly(coeffs)}")
    print(f"Mode: {mode}   epsilon = {epsilon}   n = {N}")

    y_enc, v_enc, mse, noise_mag = build_data(coeffs, mode, epsilon)
    print(f"Noise magnitude = {noise_mag}")
    print(f"Computed MSE   = {mse:.8g}")
    print(f"Bound epsilon  = {epsilon}")
    expected_pass = mse <= epsilon
    print(f"Predicted: MSE {'<=' if expected_pass else '>'} epsilon -> "
          f"{'PROOF should succeed' if expected_pass else 'PROOF should fail (disproof)'}")

    write_prover_toml(y_enc, v_enc, encode_eps(epsilon), str(N))
    print(f"Wrote {PROVER_TOML}")

    if not kzg_step(coeffs):
        print("KZG step failed. Aborting.")
        sys.exit(1)

    ok, stage = noir_pipeline(mode)

    print("\n=== FINAL VERDICT ===")
    if ok:
        if mode == "counter":
            print("UNEXPECTED: counter-example accepted. Increase noise magnitude.")
            sys.exit(2)
        print(f"PROOF VERIFIED. Polynomial P(x) = {fmt_poly(coeffs)} fits data within epsilon={epsilon}.")
        print("Statement TRUE. ZK proof generated and checked end-to-end.")
    else:
        if mode == "counter" and stage == "execute_fail":
            print("DISPROOF: witness generation rejected by circuit (range_check_64 underflow).")
            print(f"Polynomial P(x) = {fmt_poly(coeffs)} does NOT fit data within epsilon={epsilon}.")
            print("Statement FALSE. No valid proof exists.")
            sys.exit(0)
        print(f"Pipeline failed at stage: {stage}.")
        sys.exit(1)


if __name__ == "__main__":
    main()
