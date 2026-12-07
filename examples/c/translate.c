/* SPDX-License-Identifier: Apache-2.0 */
#include "hy_mt2.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s MODEL_DIR\n", argv[0]);
        return 2;
    }

    hy_mt2_model_t *model = NULL;
    hy_mt2_status_t st = hy_mt2_model_open(argv[1], NULL, NULL, &model);
    if (st != HY_MT2_OK || !model) {
        fprintf(stderr, "open failed (%d): %s\n", (int)st, hy_mt2_last_error());
        return 1;
    }

    const char *request =
        "{\"do_sample\":true,\"temperature\":0.7,\"top_p\":0.6,\"top_k\":20,"
        "\"repetition_penalty\":1.05,"
        "\"messages\":[{\"role\":\"user\","
        "\"content\":\"将以下文本翻译为中文，注意只需要输出翻译后的结果，不要额外解释：\\n\\nGood morning.\"}]}";

    hy_mt2_stream_t *stream = NULL;
    st = hy_mt2_stream_start_json(model, request, &stream);
    if (st != HY_MT2_OK || !stream) {
        fprintf(stderr, "stream_start failed (%d): %s\n", (int)st, hy_mt2_last_error());
        hy_mt2_model_close(model);
        return 1;
    }

    char *event_json = NULL;
    int exit_code = 0;
    while ((st = hy_mt2_stream_next_json(stream, &event_json)) == HY_MT2_OK && event_json != NULL) {
        /* Print final event JSON or extract delta; for a minimal C example print the final JSON line. */
        if (strstr(event_json, "\"final\":true") != NULL) {
            printf("%s\n", event_json);
        }
        hy_mt2_free_string(event_json);
        event_json = NULL;
    }
    if (st != HY_MT2_OK) {
        fprintf(stderr, "stream_next failed (%d): %s\n", (int)st, hy_mt2_last_error());
        exit_code = 1;
    }

    if (hy_mt2_stream_close(stream) != HY_MT2_OK) {
        fprintf(stderr, "stream_close failed: %s\n", hy_mt2_last_error());
        exit_code = 1;
    }
    if (hy_mt2_model_close(model) != HY_MT2_OK) {
        fprintf(stderr, "model_close failed: %s\n", hy_mt2_last_error());
        exit_code = 1;
    }
    return exit_code;
}
