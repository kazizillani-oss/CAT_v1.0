# 8085 Opcode Vault — Sample Puzzles

### 🟢 Level 1: The Phantom Register

Predict the final values of `A`, `B`, and `PC` (starting at `4200H`) without running the simulator:

```asm
MVI A, 10H
JMP VAULT
MVI B, 99H
VAULT: HLT
```

<details>
<summary>Reveal Level 1 Answer</summary>

`A = 10H`, `B = 00H` (`MVI B, 99H` is skipped!), `PC = 4208H`, all flags `0`.

```mermaid
flowchart LR
    A["4200H · MVI A, 10H"] --> J["4202H · JMP VAULT"] --> H["4207H · VAULT: HLT<br/>PC ends at 4208H"]
    J -. "jumped over" .-> M["4205H · MVI B, 99H"]
    classDef skip fill:#334155,stroke:#64748b,color:#cbd5e1,stroke-dasharray: 4 3
    class M skip
```

</details>

### 🔴 Level 2: The Secret Chip Signature (Boss Challenge)

Decode the final hex value in Accumulator `A` and the `S`, `Z`, `P`, `C` flags:

```asm
MVI A, 42H
RLC
INR A
HLT
```

<details>
<summary>Hint (Binary Trace)</summary>

`42H` in binary is `0100 0010`. `RLC` rotates every bit left by 1 position into `CY` and bit 0.

</details>

<details>
<summary>Reveal Boss Vault Answer</summary>

| Step | Result |
|---|---|
| `MVI A, 42H` | `A = 42H` (`0100 0010`) |
| `RLC` | `A = 84H` (`1000 0100`), `C = 0` |
| `INR A` | `A = 85H` (`1000 0101`) — the Intel 8085 signature! |

**Flags:** `S = 1` (MSB is 1), `Z = 0`, `AC = 0`, `P = 0` (three 1 bits = odd parity), `C = 0`.

```text
bit position :  7 6 5 4 3 2 1 0
MVI A, 42H   :  0 1 0 0 0 0 1 0   = 42H
RLC            (rotate left: bit 7 goes to CY and into bit 0)
             :  1 0 0 0 0 1 0 0   = 84H   CY = 0
INR A          (add 1, CY untouched)
             :  1 0 0 0 0 1 0 1   = 85H   S = 1 · P = 0 (three 1s)
```

</details>
