# VLIW Store Dependency Analysis Diagrams
**Created**: 2026-01-25
**Context**: VLIW architecture with 2 STORE slots, currently 2.4% utilized
**Goal**: Interleave stores INTO computation rounds to utilize unused STORE capacity

---

## Diagram 1: Current Data Flow (Bottleneck)

This diagram shows why stores cluster at the end - data dependencies force sequential execution.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#ff6b6b', 'secondaryColor': '#4ecdc4', 'tertiaryColor': '#ffe66d'}}}%%
flowchart TB
    subgraph COMPUTATION["COMPUTATION PHASE (Cycles 1-1325)"]
        direction TB
        R1[Round 1<br/>VALU: 6/6 slots] --> R2[Round 2<br/>VALU: 6/6 slots]
        R2 --> R3[Round 3<br/>VALU: 6/6 slots]
        R3 --> dots1[". . ."]
        dots1 --> R15[Round 15<br/>VALU: 6/6 slots]
        R15 --> R16[Round 16<br/>VALU: 6/6 slots]
    end

    subgraph STORE_PHASE["STORE PHASE (Cycles 1326-1327)"]
        direction LR
        S1[STORE idx_0]
        S2[STORE val_0]
        S3[STORE idx_1]
        S4[STORE val_1]
        S5[". . ."]
        S6[STORE idx_7]
        S7[STORE val_7]
    end

    subgraph WASTE["WASTED CAPACITY"]
        direction TB
        W1["STORE Slot 0: 0% used<br/>during computation"]
        W2["STORE Slot 1: 0% used<br/>during computation"]
        W3["2,656 slot-cycles<br/>WASTED"]
    end

    R16 ==>|"ALL data ready<br/>FINALLY"| STORE_PHASE

    COMPUTATION -.->|"STORE slots IDLE<br/>1325 cycles"| WASTE

    style COMPUTATION fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px
    style STORE_PHASE fill:#ff6b6b,stroke:#c92a2a,stroke-width:3px
    style WASTE fill:#ffcc00,stroke:#cc9900,stroke-width:2px
    style R16 fill:#ff6b6b,stroke:#c92a2a,stroke-width:2px
```

### Critical Path Analysis

```mermaid
%%{init: {'theme': 'base'}}%%
flowchart LR
    subgraph CRITICAL_PATH["CRITICAL PATH - Data Dependencies"]
        direction LR
        CP1["idx = tree[node]"] --> CP2["val = hash(idx)"]
        CP2 --> CP3["nav = compute_next"]
        CP3 --> CP4["Round N complete"]
        CP4 --> CP5["idx_N READY"]
        CP5 --> CP6["val_N READY"]
    end

    subgraph STORE_BLOCKED["STORES BLOCKED"]
        SB1["STORE idx_N"]
        SB2["STORE val_N"]
    end

    CP5 -.->|"Must wait"| SB1
    CP6 -.->|"Must wait"| SB2

    style CRITICAL_PATH fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style STORE_BLOCKED fill:#ffcdd2,stroke:#c62828,stroke-width:2px
    style CP4 fill:#ff6b6b,stroke:#c92a2a,stroke-width:2px
    style CP5 fill:#ff6b6b,stroke:#c92a2a,stroke-width:2px
    style CP6 fill:#ff6b6b,stroke:#c92a2a,stroke-width:2px
```

---

## Diagram 2: Proposed Interleaved Flow

This diagram shows how store interleaving would pipeline stores with computation.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#4ecdc4', 'secondaryColor': '#ff6b6b'}}}%%
flowchart TB
    subgraph PIPELINED["PIPELINED EXECUTION (Target: ~1300 cycles)"]
        direction TB

        subgraph C1["Cycle Group 1"]
            direction LR
            R1_comp["Round 1<br/>COMPUTE idx_1, val_1"]
            R1_store["STORE: --<br/>(no prev data)"]
        end

        subgraph C2["Cycle Group 2"]
            direction LR
            R2_comp["Round 2<br/>COMPUTE idx_2, val_2"]
            R2_store["STORE idx_1<br/>STORE val_1"]
        end

        subgraph C3["Cycle Group 3"]
            direction LR
            R3_comp["Round 3<br/>COMPUTE idx_3, val_3"]
            R3_store["STORE idx_2<br/>STORE val_2"]
        end

        subgraph C4["Cycle Group 4-15"]
            direction LR
            RN_comp[". . . Round N<br/>COMPUTE idx_N, val_N"]
            RN_store[". . . STORE idx_N-1<br/>STORE val_N-1"]
        end

        subgraph C16["Cycle Group 16"]
            direction LR
            R16_comp["Round 16<br/>COMPUTE idx_16, val_16"]
            R16_store["STORE idx_15<br/>STORE val_15"]
        end

        subgraph DRAIN["Drain Phase"]
            direction LR
            D_comp["-- (no compute)"]
            D_store["STORE idx_16<br/>STORE val_16"]
        end
    end

    C1 --> C2 --> C3 --> C4 --> C16 --> DRAIN

    style R1_comp fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px
    style R2_comp fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px
    style R3_comp fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px
    style RN_comp fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px
    style R16_comp fill:#4ecdc4,stroke:#2d8b8b,stroke-width:2px

    style R1_store fill:#e0e0e0,stroke:#9e9e9e,stroke-width:1px
    style R2_store fill:#81c784,stroke:#388e3c,stroke-width:2px
    style R3_store fill:#81c784,stroke:#388e3c,stroke-width:2px
    style RN_store fill:#81c784,stroke:#388e3c,stroke-width:2px
    style R16_store fill:#81c784,stroke:#388e3c,stroke-width:2px
    style D_store fill:#81c784,stroke:#388e3c,stroke-width:2px
```

### Parallel Slot Utilization

```mermaid
%%{init: {'theme': 'base'}}%%
gantt
    title STORE Slot Utilization - Interleaved vs Current
    dateFormat X
    axisFormat %s

    section Current
    VALU Work (R1-R16)     :active, c1, 0, 1325
    ALL STORES             :crit, c2, 1325, 1328
    STORE Slots IDLE       :done, c3, 0, 1325

    section Proposed
    Round 1 + no store     :active, p1, 0, 80
    Round 2 + STORE(R1)    :active, p2, 80, 160
    Round 3 + STORE(R2)    :active, p3, 160, 240
    Rounds 4-16 pipelined  :active, p4, 240, 1280
    Drain STORE(R16)       :crit, p5, 1280, 1300
```

### Timing Comparison

```mermaid
%%{init: {'theme': 'base'}}%%
flowchart LR
    subgraph BEFORE["CURRENT: 1328 Cycles"]
        direction TB
        B1["Compute Phase<br/>1325 cycles"]
        B2["Store Phase<br/>3 cycles"]
        B3["STORE util: 2.4%"]
    end

    subgraph AFTER["TARGET: ~1300 Cycles"]
        direction TB
        A1["Pipelined Phase<br/>~1280 cycles"]
        A2["Drain Phase<br/>~20 cycles"]
        A3["STORE util: ~50%"]
    end

    BEFORE -->|"-28 cycles<br/>SAVINGS"| AFTER

    style BEFORE fill:#ffcdd2,stroke:#c62828,stroke-width:2px
    style AFTER fill:#c8e6c9,stroke:#388e3c,stroke-width:2px
    style B3 fill:#ff6b6b,stroke:#c92a2a,stroke-width:2px
    style A3 fill:#4caf50,stroke:#2e7d32,stroke-width:2px
```

---

## Diagram 3: Register Allocation - Double Buffering

This diagram shows how double-buffering requires extra scratch registers.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#9c27b0', 'secondaryColor': '#ff9800'}}}%%
flowchart TB
    subgraph REG_ALLOC["REGISTER ALLOCATION STRATEGY"]
        direction TB

        subgraph CURRENT["CURRENT: Single Buffer (4 regs)"]
            direction LR
            C_idx["idx<br/>(computed)"]
            C_val["val<br/>(computed)"]
            C_addr_i["addr_idx<br/>(address)"]
            C_addr_v["addr_val<br/>(address)"]
        end

        subgraph PROPOSED["PROPOSED: Double Buffer (8 regs)"]
            direction TB

            subgraph COMPUTE_SET["COMPUTE SET (Being Computed)"]
                direction LR
                P_idx_curr["idx_current"]
                P_val_curr["val_current"]
            end

            subgraph STORE_SET["STORE SET (Ready for Store)"]
                direction LR
                P_idx_prev["idx_prev"]
                P_val_prev["val_prev"]
            end

            subgraph ADDR_REGS["ADDRESS REGISTERS"]
                direction LR
                P_addr_i["addr_idx"]
                P_addr_v["addr_val"]
            end

            subgraph SWAP_TEMP["SWAP TEMPORARIES"]
                direction LR
                P_tmp1["tmp_swap_1"]
                P_tmp2["tmp_swap_2"]
            end
        end
    end

    style CURRENT fill:#ffcdd2,stroke:#c62828,stroke-width:2px
    style PROPOSED fill:#c8e6c9,stroke:#388e3c,stroke-width:2px
    style COMPUTE_SET fill:#bbdefb,stroke:#1976d2,stroke-width:2px
    style STORE_SET fill:#fff9c4,stroke:#f9a825,stroke-width:2px
    style ADDR_REGS fill:#e1bee7,stroke:#8e24aa,stroke-width:2px
    style SWAP_TEMP fill:#d7ccc8,stroke:#795548,stroke-width:1px
```

### Double-Buffer State Machine

```mermaid
%%{init: {'theme': 'base'}}%%
stateDiagram-v2
    [*] --> Round1: Initialize

    Round1: Round 1
    Round1: COMPUTE idx_1, val_1 into CURRENT buffer
    Round1: STORE buffer: EMPTY

    SwapA: Buffer Swap
    SwapA: CURRENT -> PREV (becomes storeable)
    SwapA: Free CURRENT for next compute

    RoundN: Round N (N >= 2)
    RoundN: COMPUTE idx_N, val_N into CURRENT
    RoundN: STORE idx_N-1, val_N-1 from PREV

    SwapB: Buffer Swap
    SwapB: CURRENT <-> PREV

    Drain: Drain Phase
    Drain: No new computation
    Drain: STORE final idx, val from PREV

    Round1 --> SwapA: idx_1, val_1 ready
    SwapA --> RoundN: PREV holds R1 data
    RoundN --> SwapB: Both compute + store done
    SwapB --> RoundN: Loop for R3..R16
    RoundN --> Drain: After Round 16
    Drain --> [*]: All stored

    note right of RoundN
        PARALLEL EXECUTION:
        VALU: Computing Round N
        STORE0: Storing idx_N-1
        STORE1: Storing val_N-1
    end note
```

### Register Usage Timeline

```mermaid
%%{init: {'theme': 'base'}}%%
sequenceDiagram
    participant VALU as VALU Engine
    participant CURR as CURRENT Buffer<br/>(idx_curr, val_curr)
    participant PREV as PREV Buffer<br/>(idx_prev, val_prev)
    participant STORE as STORE Engine

    Note over VALU,STORE: Round 1 - Priming
    VALU->>CURR: Compute idx_1, val_1
    Note over STORE: IDLE (no prev data)

    Note over VALU,STORE: Buffer Swap
    CURR-->>PREV: Swap buffers

    Note over VALU,STORE: Round 2 - Pipelined
    par Parallel Execution
        VALU->>CURR: Compute idx_2, val_2
        PREV->>STORE: STORE idx_1, val_1
    end

    Note over VALU,STORE: Buffer Swap
    CURR-->>PREV: Swap buffers

    Note over VALU,STORE: Round 3..16 - Steady State
    par Parallel Execution
        VALU->>CURR: Compute idx_N, val_N
        PREV->>STORE: STORE idx_N-1, val_N-1
    end

    Note over VALU,STORE: Drain Phase
    PREV->>STORE: STORE idx_16, val_16
    Note over VALU: IDLE
```

---

## Summary: Why This Works

```mermaid
%%{init: {'theme': 'base'}}%%
flowchart TB
    subgraph PROBLEM["THE PROBLEM"]
        direction TB
        P1["Data dependencies force<br/>COMPUTE before STORE"]
        P2["All 16 rounds must complete<br/>before ANY store"]
        P3["STORE slots idle for<br/>1325 of 1328 cycles"]
        P4["Utilization: 2.4%"]
    end

    subgraph INSIGHT["THE INSIGHT"]
        direction TB
        I1["Round N-1 data is READY<br/>while Round N computes"]
        I2["STORE of Round N-1<br/>can overlap with<br/>COMPUTE of Round N"]
        I3["Need double-buffer to<br/>hold both datasets"]
    end

    subgraph SOLUTION["THE SOLUTION"]
        direction TB
        S1["Double-buffer registers:<br/>CURRENT + PREV"]
        S2["Pipeline stores with compute:<br/>STORE(N-1) || COMPUTE(N)"]
        S3["Utilize both STORE slots<br/>every cycle"]
        S4["Target: ~50% STORE util"]
    end

    subgraph SAVINGS["EXPECTED SAVINGS"]
        direction TB
        E1["Current: 1328 cycles"]
        E2["Target: ~1300 cycles"]
        E3["Savings: ~28 cycles<br/>(2.1% improvement)"]
    end

    PROBLEM --> INSIGHT
    INSIGHT --> SOLUTION
    SOLUTION --> SAVINGS

    style PROBLEM fill:#ffcdd2,stroke:#c62828,stroke-width:2px
    style INSIGHT fill:#fff9c4,stroke:#f9a825,stroke-width:2px
    style SOLUTION fill:#c8e6c9,stroke:#388e3c,stroke-width:2px
    style SAVINGS fill:#bbdefb,stroke:#1976d2,stroke-width:2px
```

---

## Rendering Instructions

These diagrams can be rendered using:

1. **GitHub**: Paste into any `.md` file - GitHub renders Mermaid natively
2. **Mermaid Live Editor**: https://mermaid.live - paste code to preview
3. **VS Code**: Install "Mermaid Preview" extension
4. **Export to PNG/SVG**: Use Mermaid CLI: `mmdc -i diagram.mmd -o diagram.png`

## Files Referenced
- `perf_takehome.py` - Main VLIW kernel builder
- `STAGGERED_STORE_FIX_NOTES.md` - Previous optimization attempt
- `wolfram_planning/05_grok_bottleneck_analysis.md` - Utilization analysis
