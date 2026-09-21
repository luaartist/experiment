# 🌌 Dispersed IPFS Swarm Inference Architecture

**Document Version**: `1.0.0-PROPOSAL`  
**Classification**: `Advanced Decentralized AI Computing Architecture`  
**Target Repositories**: `luaartist/IPFS-hash_locker` & `luaartist/vessel-production`

---

## 1. Executive Summary & Paradigm Shift

Traditional Large Language Model (LLM) serving requires a monolithic GPU cluster capable of loading hundreds of gigabytes of raw weights (e.g., 70B, 405B, or multi-expert MoE architectures) into persistent, high-cost VRAM before inference can begin.

The **IPFS Swarm Inference Architecture** completely eliminates this monolithic hardware requirement. Instead of loading an entire model onto a single local machine or centralized GPU cluster, **the open weights are dispersed as a decentralized swarm of independent parameter slices across the IPFS network**.

```mermaid
graph TD
    subgraph Decentralized IPFS Swarm
        A[Model Manifest DAG] --> B1[CID: Layer 01 Attention]
        A --> B2[CID: Layer 01 FFN / MoE Expert 0]
        A --> B3[CID: Layer 01 MoE Expert 1]
        A --> B4[CID: Layer 01 MoE Expert N...]
        A --> BN[CID: Layer 64...]
    end

    subgraph Inference Gateway & Router
        P[User Prompt / Context] --> R[Vessel Token Router & Gating Network]
        R -->|Predict Active Experts| G[Targeted CID Fetch List]
    end

    subgraph Dynamic GPU Swarm Compute Nodes
        G -->|Selective Peer-to-Peer Stream| D1[Node A: GPU 0 VRAM]
        G -->|Selective Peer-to-Peer Stream| D2[Node B: GPU 1 VRAM]
        D1 -->|Zero-Copy DMA via DLPack / mmap| E1[JIT Forward Pass Computation]
        D2 -->|Zero-Copy DMA via DLPack / mmap| E2[JIT Forward Pass Computation]
        E1 -->|Forward Output Activation Tensor| E2
        E1 -.->|Immediate Ephemeral Eviction| V1[Free VRAM]
        E2 -.->|Immediate Ephemeral Eviction| V2[Free VRAM]
    end

    E2 --> O[Generated Token Stream / OpenAI API Response]
```

---

## 2. Parameter Slicing & Content-Addressed Decomposition

In this architecture, models are not stored as monolithic 50 GB to 500 GB `.safetensors` files. They are decomposed at serialization time into granular, self-describing cryptographic units:

1. **Transformer Layers**: Attention projections ($W_q, W_k, W_v, W_o$) and normalization layers stored as distinct IPLD blocks.
2. **Sparse Mixture-of-Experts (MoE) Blocks**: In modern MoE architectures (such as 8x7B, 16x128B, or DeepSeek-V3), each expert sub-network is decoupled into its own content-addressed CID:
   $$	ext{CID}_{	ext{expert}} = 	ext{IPFS\_Hash}(	ext{Layer}_i \cdot 	ext{Expert}_j)$$

### Bandwidth & Memory Efficiency Formula
In a sparse MoE model with $N$ total experts where only $k$ experts are activated per token ($k \ll N$):
$$	ext{Memory Overhead} = rac{k}{N} \cdot M_{	ext{total}}$$
For a 128-expert model activating 8 experts, **93.75% of model weights are never fetched, decrypted, or loaded into VRAM**.

---

## 3. Zero-Copy JIT Memory Pipeline (DLPack / mmap)

To enable volunteer, leased, or distributed edge GPUs to compute on incoming IPFS parameter slices without CPU bottlenecks, the system bypasses standard disk and memory serialization:

```
[ IPFS Bitswap / CAR Stream ]
               │
               ▼ (Zero-Copy Kernel Direct I/O)
[ Memory-Mapped File Page Cache (mmap) ]
               │
               ▼ (Direct DMA Transfer via DLPack / CUDA IPC)
[ GPU VRAM Tensor Buffers (cudaMallocAsync) ]
               │
               ▼
[ Tensor Core Matrix Multiplication (FP8 / BF16 / INT4) ]
               │
               ▼
[ Immediate VRAM Eviction (cudaFreeAsync / ZeroMemory) ]
```

* **Elimination of Host Bottlenecks**: Data moves directly from kernel network buffers / mmap slices into GPU VRAM using unified memory protocols and **DLPack** interoperability, completely avoiding Python GIL contention and system RAM saturation.
* **Instant Activation Eviction**: As soon as the forward pass for a specific layer/expert completes, the parameter slice is evicted from GPU VRAM, freeing space for the next scheduled layer.

---

## 4. Ephemeral Cryptographic Bonding & Secret Sauce Protection

When combined with the **HLK v1 Wire Container**, open weights remain fully protected and licensed while distributed over public IPFS nodes:

1. **Encrypted Parameter Slices**: Each parameter slice on IPFS is an authenticated AEAD ciphertext encrypted with a per-slice subkey.
2. **Session HKDF Fanout**: The central Vessel licensing gateway issues time-bounded, cryptographically signed session tokens.
3. **JIT In-VRAM Decryption**: The GPU node derives the ephemeral subkey and decrypts the slice directly in GPU memory immediately before matrix multiplication.
4. **Zero Persistent Plaintext**: Inactive parameters and master keys are never stored on disk, making weight extraction by untrusted host providers mathematically impossible.

---

## 5. Distributed Swarm Pipeline

* **Heterogeneous Hardware Utilization**: A consumer GPU with 16 GB VRAM can participate in serving a 405B parameter model by computing only its assigned layer or active MoE slices.
* **Network-Wide Latency Optimization**: Popular layers and common expert blocks are naturally cached and pinned across geographically proximate IPFS peers via DHTBitswap, reducing peer-to-peer latency over time.

---

## 6. Implementation Roadmap in `IPFS-hash_locker` & `vessel-production`

| Phase | Milestone | Deliverable | Status |
|---|---|---|:---:|
| **Phase 1** | Parameter Slicer & CID Indexer | `ipfs_locker/swarm/slicer.py` (Decompose SafeTensors into IPLD blocks) | 🔴 **`[ACTION_REQUIRED: ACTIVE_REFINEMENT]`** |
| **Phase 2** | Zero-Copy DLPack VRAM Streamer | `ipfs_locker/swarm/streamer.py` (Direct mmap $ightarrow$ GPU memory pipeline) | 🔴 **`[ACTION_REQUIRED: ACTIVE_REFINEMENT]`** |
| **Phase 3** | Vessel Gating & Swarm Router | `vessel-production/backend/swarm_router.py` (Selective token routing) | 🟡 **`[INTEGRATION_PENDING: DECENTRALIZED_STORAGE]`** |
| **Phase 4** | Cryptographic Weight Bonding | `ipfs_locker/hlk.py` + Ephemeral HKDF session key exchange | 🟢 **`[VERIFIED_CANONICAL]`** |
