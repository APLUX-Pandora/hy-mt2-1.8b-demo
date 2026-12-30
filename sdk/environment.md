# Device prerequisites

- Compatible Qualcomm Linux AArch64 device (QCS8550, QCS8625, QCS8275 / IQ8, or QCS9075 / IQ9; QCS6490 is not supported by PNPU).
- Ubuntu 22.04 / 24.04 / 26.04 (AArch64) with standard system C/C++ runtime libraries (`libc`, `libm`, `libstdc++`, `libgcc_s`).
- Aidlux LMS installed and activated (`sudo lms check` returns `true`).
- Qualcomm DSP firmware and FastRPC/BSP drivers installed on the device.
- Python 3.10–3.12 with `venv` support.
