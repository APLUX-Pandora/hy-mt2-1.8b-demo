# Licensing

| Component | Terms |
|---|---|
| Application, examples, headers and Python binding | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| APLUX proprietary contributions in the SDK library | [Pandora Chinese](LICENSES/Pandora-Model-SDK.zh-CN.txt), [English translation](LICENSES/Pandora-Model-SDK.en.txt) |
| Compiled JSON support | [Third-party notices](NOTICE), [MIT and accompanying terms](LICENSES/nlohmann-json.txt) |
| Included PNPU runtime (`llama.cpp` / `ggml` statically linked into `libhy_mt2.so` and Hexagon HTP DSP skels in `sdk/lib/pnpu/`) | [MIT License](LICENSES/llama-cpp-MIT.txt), [SDK third-party notices](sdk/lib/THIRD_PARTY_NOTICES.txt) and [accompanying license texts](sdk/lib/LICENSES/) |
| External model weights | Their accompanying model licenses; distributed separately |
| External device BSP/drivers, AidLMS, FastRPC, DSP firmware and basic system libraries | Their accompanying terms; device prerequisites, not bundled |

Pandora terms apply only to rights APLUX owns or may license. Binary form does not establish ownership of upstream components. Third-party permissions and required attribution remain intact. Application code does not become proprietary merely because it calls the SDK.

Keep the scoped SDK notices and full applicable license texts with standalone library deliveries. Model licenses and attribution accompany the separate model packages. `sdk/lib/libhy_mt2.so` statically links `llama.cpp` / `ggml` (MIT License) and pairs with Hexagon HTP DSP skels in `sdk/lib/pnpu/`. These bundled components retain their open-source and supplier terms; the Pandora agreement does not relicense them. Compatible BSP/drivers, AidLMS, FastRPC, DSP firmware and basic system libraries remain external device prerequisites.
