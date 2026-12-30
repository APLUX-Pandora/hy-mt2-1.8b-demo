# Runtime

`pandora_hy_mt2_1_8b` · Hardware settings for advanced use: CPU affinity, PNPU performance mode and NPU device selection.

Most applications do not need this page. When you load a model without `runtime=`, or with `runtime=None`, the SDK applies the default settings below. Use a Runtime only to change those settings.

## Defaults

| Setting | Default |
| --- | --- |
| CPU affinity | `"default"`: the SDK's recommended CPUs for the detected SoC |
| Performance mode | `"burst"` |
| NPU device | `0` |

The recommended CPUs are QCS8625: CPU 2, 3, 7 (`0x8c`); QCS8275: CPU 1, 2, 3 (`0x0e`); all other SoCs, including QCS8550 and QCS9075: CPU 5, 6, 7 (`0xe0`).

A six-core QCS8550 uses CPU 3, 4, 5 (`0x38`).

## Options

| Option | Values |
| --- | --- |
| `CpuOptions.affinity` | `"default"`, or a nonempty list of CPU IDs such as `[1, 2, 3]`. The CPUs must exist, be online and be allowed for the process. |
| `CpuOptions.audio_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs. |
| `CpuOptions.video_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs. |
| `CpuOptions.vision_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs. |
| `PnpuOptions.performance_mode` | One of the supported performance modes below (default `"burst"`). |
| `PnpuOptions.device_id` | Single physical NPU integer (default `0`) or a non-empty list of unique NPU IDs (for example `[0, 1]` on QCS9075 for cooperative dual-NPU execution). |

Invalid types or values raise an error when the Runtime is created. Unsupported settings, missing CPUs and unavailable devices raise an error; the SDK never ignores, narrows or replaces a setting silently. Settings are fixed for the lifetime of a Runtime.

## Performance modes

| Mode | RPC polling |
| --- | --- |
| `"burst"`, `"sustained_high_performance"`, `"high_performance"` | On |
| `"balanced"`, `"low_balanced"` | Off |
| `"high_power_saver"`, `"power_saver"`, `"low_power_saver"` | Off |

The modes are listed from highest performance to lowest power. Unsupported modes (`"system_settings"`, `"extreme_power_saver"`) raise `UnsupportedFeatureError` when loading the model.

## Supported by this SDK

| Option | Supported values |
| --- | --- |
| CPU affinity | All values above |
| Audio / video / vision affinity | Validated by `Runtime` on creation; unused by this text-only translation SDK (defaults inherit `affinity`). |
| Performance mode | `"burst"`, `"sustained_high_performance"`, `"high_performance"`, `"balanced"`, `"low_balanced"`, `"high_power_saver"`, `"power_saver"`, `"low_power_saver"` |
| NPU device | Physical NPU IDs available on the target (`0` on single-NPU devices; `0`, `1`, or `[0, 1]` on dual-NPU QCS9075). Requesting an unavailable device raises `UnsupportedFeatureError`. |

## Usage

```python
from pandora_hy_mt2_1_8b import CpuOptions, LanguageModel, PnpuOptions, Runtime

with Runtime(
    cpu=CpuOptions(affinity="default"),
    pnpu=PnpuOptions(performance_mode="burst", device_id=0),
) as runtime:
    with LanguageModel.from_pretrained(
        "models/targets/pnpu/HY-MT2-1.8B-Q4_K_M.pnpu",
        runtime=runtime,
    ) as model:
        result = model.generate(
            [{"role": "user", "content": "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：\n\n你好。"}],
            do_sample=True,
            temperature=0.7,
            top_p=0.6,
            top_k=20,
            repetition_penalty=1.05,
        )
        print(result.text)
    print(runtime.status())
```

## Status

`runtime.status()` returns a read-only snapshot of the settings submitted to the backend:

| Field | Meaning |
| --- | --- |
| `soc_id` | Detected SoC ID, or `None` |
| `cpu_affinity` | Requested affinity |
| `cpu_mask` | Submitted CPU mask, such as `"0xe0"` |
| `audio_cpu_affinity`, `audio_cpu_mask` | Audio preprocessing affinity and resolved CPU mask |
| `video_cpu_affinity`, `video_cpu_mask` | Video preprocessing affinity and resolved CPU mask |
| `vision_cpu_affinity`, `vision_cpu_mask` | Vision preprocessing affinity and resolved CPU mask |
| `performance_mode`, `device_id`, `device_ids` | Submitted PNPU settings |
| `rpc_control_latency_us`, `rpc_polling_time_us` | Submitted RPC settings |

## Lifecycle

Without `runtime=`, each model owns its default Runtime and releases it on close. A Runtime you create can be shared by several models of this SDK in one process; each model keeps a reference. Finish requests and close streams first, then close the models, then close the Runtime. Closing the Runtime early does not invalidate loaded models. `close()` is safe to call twice.

Run the NPU models of different Demos in separate processes.

Hy-MT2 allows one loaded model per process. Reuse an open Runtime for successive models.

C applications use the same settings through [pandora_runtime.h](include/pandora_runtime.h); see the [C ABI](../docs/C_ABI.md).
