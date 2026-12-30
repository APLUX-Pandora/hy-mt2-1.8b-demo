# Model setup

## Device requirements

- A compatible Linux device with Aidlux LMS (`sudo lms check` returns true), drivers, DSP firmware and BSP/FastRPC support.
- Python 3.10–3.12 in the Demo environment (see [Install](../README.md#1-install)).
- The SDK includes its PNPU runtime and Hexagon HTP DSP skels.

See [device prerequisites](../sdk/environment.md) for system libraries.

## Targets

One encrypted `.pnpu` package works across all supported Qualcomm SoCs below (QCS6490 is not supported by PNPU):

| SoC | Target folder |
| --- | --- |
| QCS8550 | `targets/pnpu` |
| QCS9075 / IQ9 | `targets/pnpu` |
| QCS8625 | `targets/pnpu` |
| QCS8275 / IQ8 | `targets/pnpu` |

## Download

From the Demo root, in the activated environment, download the encrypted `.pnpu` model file from Hugging Face (`hf auth login` first if the repository is private):

```bash
hf download APLUX-Pandora/Hy-MT2-1.8B --local-dir models --include "targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu"
```

Available variants in `APLUX-Pandora/Hy-MT2-1.8B`:

| File | Quantization | Supported SoCs | Notes |
| --- | --- | --- | --- |
| `targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu` | Q4_K_M | QCS8550, QCS8625, QCS8275, QCS9075 | Recommended default variant |

## Folder layout

After the download, `models/` in a Demo clone looks like this:

```text
models/
├── README.md                      # included in the Demo checkout
└── targets/pnpu/
    └── HY-MT2-1.8B-Q4_K_M.pnpu
```

Pass the `.pnpu` file path explicitly to the Python SDK (`LanguageModel.from_pretrained("models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu")`), C ABI (`hy_mt2_model_open`), or Web Demo (`--model-file`).

## PNPU backend

The PNPU backend loads encrypted `.pnpu` packages verified at load time with live Aidlux LMS authorization. Plaintext, unencrypted, downgraded, or tampered model files are rejected.

## Troubleshooting

| Message or symptom | What to do |
| --- | --- |
| LMS check returns false | Activate the device with Aidlux LMS before loading the model. |
| PNPU model file not found | Verify the `--model-file` path matches the downloaded `.pnpu` file under `models/targets/pnpu/`. |
| Plaintext or invalid `.pnpu` rejected | Download the official encrypted `.pnpu` file from `APLUX-Pandora/Hy-MT2-1.8B`. |
